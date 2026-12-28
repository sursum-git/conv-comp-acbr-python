"""Lê arquivo histórico BB de títulos capturados para conferência."""

import argparse
from pathlib import Path

from pagfor import parse_bb_captured_titles_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo", type=Path, help="Arquivo BB CNAB 030/010 a conferir")
    args = parser.parse_args()
    result = parse_bb_captured_titles_file(args.arquivo.read_bytes())
    for batch in result.batches:
        print(f"Lote {batch.number}: {len(batch.titles)} títulos, total confere: {batch.total_matches}")
        for title in batch.titles:
            print(f"  {title.document_number}: {title.creditor.name}, vencimento {title.due_date}, valor {title.nominal_amount}")


if __name__ == "__main__":
    main()
