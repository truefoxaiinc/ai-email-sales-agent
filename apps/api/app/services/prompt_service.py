from importlib.resources import files

from app.prompts import CLASSIFICATION_VERSION, REPLY_VERSION, REVISION_VERSION, SALES_EXTRACTION_VERSION


def load_prompt(filename: str) -> str:
    return files("app.prompts").joinpath(filename).read_text(encoding="utf-8").strip()


def classification_prompt() -> tuple[str, str]:
    return CLASSIFICATION_VERSION, load_prompt("classification_v1.txt")


def reply_prompt(revision: bool = False) -> tuple[str, str]:
    if revision:
        return REVISION_VERSION, load_prompt("revision_v1.txt") + "\n" + load_prompt("reply_v1.txt")
    return REPLY_VERSION, load_prompt("reply_v1.txt")


def sales_extraction_prompt() -> tuple[str, str]:
    return SALES_EXTRACTION_VERSION, load_prompt("sales_extraction_v1.txt")
