def record(*fields):
    row = bytearray(b" " * 240)
    for position, text in fields:
        value = text.encode("latin-1")
        row[position - 1:position - 1 + len(value)] = value
    assert len(row) == 240
    return bytes(row)


def z(batch=1, sequence=2, codes=""):
    return record((1, f"001{batch:04d}3{sequence:05d}Z"), (15, "A" * 64),
                  (79, "P" * 25), (231, codes))


def w(batch=1, sequence=2, text="COMPLEMENTO W", codes=""):
    return record((1, f"001{batch:04d}3{sequence:05d}W"), (15, text), (231, codes))


def contents(*batches, stage="PROCESSAMEJ", sep=b"\r\n"):
    identity = b"2" + b"12345678000195"
    rows = [record((1, "00100000"), (18, identity.decode("ascii")), (143, "2"), (181, stage))]
    for batch in batches:
        rows.extend(row[:17] + identity + row[32:] if row[7:8] == b"1" and row[17:32] == b" " * 15 else row
                    for row in batch)
    rows.append(record((1, "00199999"), (18, f"{len(batches):06d}{len(rows) + 1:06d}")))
    return sep.join(rows) + sep
