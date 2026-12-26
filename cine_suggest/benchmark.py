"""Reproduce the hybrid model benchmark on a local MovieLens catalog."""
import argparse
import hashlib
import json
from pathlib import Path
from .engine import load_catalog
from .evaluate import load_ratings
from .hybrid import temporal_benchmark

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--output",type=Path)
    p.add_argument("--k",type=int,default=10)
    a=p.parse_args()
    catalog=load_catalog(a.data/"movies.csv")
    ratings=load_ratings(a.data/"ratings.csv",set(catalog.movieId))
    result=temporal_benchmark(catalog,ratings,a.k)
    result["dataset_sha256"]={name:hashlib.sha256((a.data/name).read_bytes()).hexdigest()
                              for name in ("movies.csv","ratings.csv")}
    text=json.dumps(result,indent=2)
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(text+"\n")
    print(text)

if __name__=="__main__":
    main()
