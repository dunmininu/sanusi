# FROM python:3.8.3

# ENV PYTHONDONTWRITEBYTECODE 1

# ENV PYTHONUNBUFFERED 1

# RUN mkdir /app

# WORKDIR /app


# RUN apt-get update && \
#     apt-get install -y default-mysql-client default-libmysqlclient-dev

# RUN pip install --upgrade pip  
# RUN pip install python-decouple

# COPY requirements.txt /app/

# RUN pip install -r requirements.txt

# COPY . /app/

# EXPOSE 4001

# RUN chmod +x ./docker-entrypoint.sh
# CMD ["./docker-entrypoint.sh"] 
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    python3-dev \
    build-essential \
    netcat-openbsd \
    curl \
    git \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy pip configuration first
COPY pip.conf /etc/pip.conf


COPY requirements.txt .

RUN pip install --upgrade pip

RUN pip install --upgrade setuptools==70.0.0 wheel==0.43.0 pip==24.0

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

COPY ./entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]

