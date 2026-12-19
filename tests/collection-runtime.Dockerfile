FROM python:3.13.7-slim-bookworm@sha256:adafcc17694d715c905b4c7bebd96907a1fd5cf183395f0ebc4d3428bd22d92d

RUN apt-get update \
    && apt-get install -y --no-install-recommends strace=6.1-0.1 \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir \
    iniconfig==2.1.0 packaging==25.0 pluggy==1.6.0 pygments==2.19.2 pytest==8.4.2

ENV PYTHONDONTWRITEBYTECODE=1
