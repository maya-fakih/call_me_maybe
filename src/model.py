import json
import numpy as np

from typing import Any
from llm_sdk import Small_LLM_Model
from engine.pda import PDA
from debug import log
from engine.prefix_tree import PrefixTree, PrefixNode
from time import perf_counter

class Model:
    """Generate grammar-constrained function calls."""

    def __init__(
        self,
        model: Small_LLM_Model,
        functions: list[dict[str, Any]],
        rules: dict[str, object],
    ) -> None:
        self.model = model
        self.functions = functions
        self.rules = rules
        self.forced_char_count = 0
        self.prefix_tree: PrefixTree | None = None
        # we are trying to compress pda states into bit wise representation
        # of addmissable pda stacks masks ie the addmisibility masks
        # where these stacks are cached
        # frozenset is a locked set which makes it hashable
        # all our keys point to values that are n dimentional arrays
        # each numpy array holds a compressed admissibility mask\
        # each array here is 1d and holds an int at each cell
        # these ints represent each one 8 bits as this is the most convinient with numpy
        # basically since 8 is the smallest mem register making this ensure the least padding
        self.admissable_cache: dict[frozenset[str], np.ndarray] = {}

        self.selection_prompt = (
            "Select the best function for the user's request. "
            "Return a JSON object containing name and parameters. "
            "Do not execute the function.\n"
        )

        self.parameter_prompt = (
            "Extract the correct parameter values from the user's request "
            "according to the selected function definition. "
            "Respect parameter types. Return only the JSON object.\n"
            "Preserve literal text, punctuation and embedded quotation marks."
        )

    def _build_prefix_tree(self, vocab_size: int) -> None:
        """Build the prefix tree from the model vocabulary"""
        tree = PrefixTree()
        for token_id in range(vocab_size):
            token = self.model.decode([token_id])
            tree.insert(token, token_id)
        self.prefix_tree = tree

    def generate_json(self, prompts: list[dict[str, Any]], output_file: str) -> None:
        """Generate function calls and save them in a json file"""
        results = []

        for item in prompts:
            prompt = item['prompt']
            response = self.generate_response(prompt)
            results.append(
                {
                    "prompt": prompt,
                    **response
                }
            )
        with open(output_file, 'w', encoding="utf-8") as out:
            # json.dump writes to a file whereas json.dumps returns a string
            log("we are done generated the whole json and dumped it")
            json.dump(results, out, indent=4, ensure_ascii=False)

    def _selection_context(self, prompt: str) -> list[int]:
        """Build the function selection context."""
        functions = [
            {
                "name": fn["name"],
                "description": fn["description"]
            }
            for fn in self.functions
        ]

        context = (
            self.selection_prompt
            + "\nAvailable functions:\n"
            + json.dumps(functions, separators=(",", ":"))
            + "\nUser: " + prompt
            + "\nOutput:\n"
        )

        return self.model.encode(context)[0].tolist()

    def _parameter_context(
        self,
        prompt: str,
        function: dict[str, Any]
    ) -> list[int]:
        """Build the argument extraction context."""
        instructions = self.parameter_prompt

        if "regex" in function["parameters"]:
            instructions += (
                "Preserve the source string and replacement exactly. "
                "For literal text matching, match the requested literal text. "
                "For character categories, match every requested character. "
                "Use the simplest correct Python regular expression. "
                "Avoid unnecessary wildcards and repeated expressions. "
                "Double regex backslashes when writing JSON. "
                "Close the string once the pattern is complete.\n"
                "Use Python re syntax, without enclosing slash delimiters. "
            )

        context = (
            instructions
            + "\nSelected function:\n"
            + json.dumps(function, separators=(",", ":"))
            + "\nUser: " + prompt
            + "\nOutput:\n"
        )

        return self.model.encode(context)[0].tolist()

    def generate_response(self, prompt: str) -> dict[str, Any]:
        """Generate one grammar-constrained function call."""
        pda = PDA(self.rules, "call")
        input_ids = self._selection_context(prompt)

        generated_text = ""
        generated_ids = []
        selected_function = None

        print(f"Selection context: {len(input_ids)} tokens")

        while not pda.is_complete():
            start = perf_counter()
            logits = self.model.get_logits_from_input_ids(input_ids)
            inference_time = perf_counter() - start

            start = perf_counter()
            masked_logits = self._mask_logits(logits, pda)
            masking_time = perf_counter() - start

            token_id = self._select_token(masked_logits)

            if token_id is None:
                token = pda.force_char()
                self.forced_char_count += 1
                new_ids = self.model.encode(token)[0].tolist()
            else:
                token = self.model.decode([token_id])
                new_ids = [token_id]

            pda.stacks = pda._simulate_token(token)
            generated_text += token
            generated_ids.extend(new_ids)
            input_ids.extend(new_ids)

            print(
                f"Inference: {inference_time:.3f}s | "
                f"Masking: {masking_time:.3f}s"
            )
            log(f"generated token: {token!r}")

            if selected_function is None:
                selected_function = self._get_selected_function(
                    generated_text
                )

                if selected_function is not None:
                    input_ids = (
                        self._parameter_context(prompt, selected_function)
                        + generated_ids
                    )

                    print(f"Selected: {selected_function['name']}")
                    print(f"New context: {len(input_ids)} tokens")

        return json.loads(generated_text)

    def _mask_logits(self, logits: list[float], pda: PDA) -> list[float]:
        """mask tokens that violate the current grammar state"""
        if self.prefix_tree is None:
            self._build_prefix_tree(len(logits))

        assert self.prefix_tree is not None
        resolved = pda._resolve(pda.stacks)
        # we define our possible stacks as a string representation
        key = frozenset(repr(stack) for stack in resolved)
        # look for our exact stack state in our cache
        packed = self.admissable_cache.get(key)
        # if we find it we use this cache jackpot and
        # dont bother searching the pda
        if packed is not None:
            mask = np.unpackbits(packed, count=len(logits))
            return np.where(mask, logits, -np.inf).tolist()

        # traverse my normal loop if we dont have that state
        # and cache it for the future
        mask = np.zeros(len(logits), dtype=bool)
        pending = [(self.prefix_tree.root, pda.stacks, resolved)]
        while pending:
            node, stacks, resolved = pending.pop()
            # instead of looping over possibilities and setting bools
            # we now update the mask which is compressed
            if node.token_ids:
                mask[node.token_ids] = True

            if not node.children:
                continue

            if resolved is None:
                resolved = pda._resolve(stacks)

            for char, child in node.children.items():
                successors = pda._consume_char(resolved, char)
                if successors:
                    next = resolved if successors == stacks else None
                    pending.append((child, successors, next))

        # compress and save addmisibility mask
        self.admissable_cache[key] = np.packbits(mask)
        # construct the masked logits and return them
        return np.where(mask, logits, -np.inf).tolist()

    def _select_token(self, masked_logits: list[float]) -> int:
        """select the highest ranking addmissible token"""
        token_id = max(
            range(len(masked_logits)),
            key = lambda i: masked_logits[i]
        )

        if masked_logits[token_id] == float("-inf"):
            return None
        return token_id

    def _get_selected_function(
        self, generated_text: str
    ) -> dict[str, Any] | None:
        """Retrieve the function definition once its name is generated."""
        _, separator, remaining = generated_text.partition(":")

        if not separator:
            return None

        try:
            name, _ = json.JSONDecoder().raw_decode(remaining.lstrip())
        except json.JSONDecodeError:
            return None

        return next(
            (fn for fn in self.functions if fn["name"] == name),
            None
        )