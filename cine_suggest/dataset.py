"""Download MovieLens from GroupLens only after the user accepts the data terms."""
from pathlib import Path
from urllib.request import urlopen
import tempfile
import shutil
import zipfile
import hashlib

URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"
REQUIRED = ("movies.csv", "ratings.csv", "tags.csv", "links.csv", "README.txt")

def ready(path):
    return all((Path(path)/name).is_file() for name in REQUIRED[:3])

def download(path):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        root = Path(tmp)
        archive = root/"dataset.zip"
        with urlopen(URL, timeout=45) as response, archive.open("wb") as f:
            content = response.read(15_000_001)
            if len(content) > 15_000_000:
                raise ValueError("Dataset exceeds expected size")
            f.write(content)
        extracted = root/"extract"
        extracted.mkdir()
        with zipfile.ZipFile(archive) as z:
            for name in REQUIRED:
                info = z.getinfo("ml-latest-small/"+name)
                if info.file_size > 40_000_000:
                    raise ValueError("Unexpected dataset file size")
                with z.open(info) as src, (extracted/name).open("wb") as out:
                    shutil.copyfileobj(src,out)
        destination.mkdir(exist_ok=True)
        for name in REQUIRED:
            (extracted/name).replace(destination/name)
        return hashlib.sha256(content).hexdigest()
