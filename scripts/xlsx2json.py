#!/usr/bin/env python3
"""Краткое описание модуля.

Автор:
Дата:
"""

from __future__ import annotations

import argparse
from typing import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)

    print("Hello from Python!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
