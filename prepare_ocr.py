"""Загружает проверенные языковые модели Tesseract для разработки и сборки."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen


TESSDATA = Path(__file__).resolve().parent / 'build' / 'ocr' / 'tessdata'
_BASE_URL = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/'
_MODEL_REVISION = '923915d4ced2a7235221788285785a29c4a42d4a'
_FILES = {
    'rus.traineddata': (_MODEL_REVISION, 'e16e5e036cce1d9ec2b00063cf8b54472625b9e14d893a169e2b0dedeb4df225'),
    'eng.traineddata': (_MODEL_REVISION, '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2'),
    'LICENSE': ('main', 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'),
}


def prepare_ocr():
    TESSDATA.mkdir(parents=True, exist_ok=True)
    for name, (revision, checksum) in _FILES.items():
        path = TESSDATA / name
        if path.is_file() and sha256(path.read_bytes()).hexdigest() == checksum:
            continue
        with urlopen(f'{_BASE_URL}{revision}/{name}', timeout=30) as response:
            data = response.read()
        if sha256(data).hexdigest() != checksum:
            raise RuntimeError(f'Не совпала контрольная сумма файла OCR: {name}')
        path.write_bytes(data)
    return TESSDATA


if __name__ == '__main__':
    print(prepare_ocr())
