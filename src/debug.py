DEBUG = False

def log(message: str) -> None:
    """"Printt debugging info"""
    if DEBUG:
        print(message, flush = True)