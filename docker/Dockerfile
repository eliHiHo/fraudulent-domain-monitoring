FROM debian:12-slim
RUN apt update \
  && apt install -y python3 python3-pip libmariadb-dev default-libmysqlclient-dev build-essential gcc python3-dev musl-dev curl docker.io libicu-dev python3-icu tesseract-ocr fonts-dejavu-core libgl1 libglib2.0-0 \
  && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --break-system-packages mariadb playwright vt-py jellyfish pillow pytesseract tldextract ocr_stringdist peewee pytest pytest-asyncio lxml opencv-python scikit-image

RUN useradd -m pyrunner

RUN playwright install-deps chromium
RUN su -c "playwright install --only-shell chromium" pyrunner

ADD src /opt/fraudulent-domain-monitoring
COPY docker/entrypoint.sh /
RUN chmod +x /entrypoint.sh
# Root required to get worker id
ENTRYPOINT ["/entrypoint.sh"]
