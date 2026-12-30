"""Small stratified, deterministic sample of the two public regional speech sets."""

from collections import Counter

import pyarrow.parquet as pq


def regional():
    from tools.bench import BASE, RATE, audio

    for file, groups, per_group in (("ke.parquet", 9, 10), ("wu.parquet", 3, 5)):
        with pq.ParquetFile(BASE / file) as db:
            counts = Counter()
            for batch in db.iter_batches(batch_size=32, use_threads=False):
                for row in batch.to_pylist():
                    if "Dialect" in row:
                        group, blob, ref = row["Dialect"], row["audio"]["bytes"], row["Text"]
                    else:
                        group, blob, ref = "Wu-" + row["utt_id"][:4], row["audio"], row["label"]
                    if counts[group] >= per_group or not ref:
                        continue
                    x = audio(blob)
                    if not 1.5 <= len(x) / RATE <= 10:
                        continue
                    counts[group] += 1
                    yield group, x, ref
                if sum(counts.values()) == groups * per_group:
                    break
            if sum(counts.values()) != groups * per_group:
                raise ValueError("Incomplete regional set")
