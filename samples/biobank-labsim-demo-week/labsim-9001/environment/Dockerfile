FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==8.3.3 && useradd -m -s /bin/bash agent
COPY repo /app
RUN chown -R agent:agent /app
ENV LABSIM_URL=http://labsim:8080
USER agent
WORKDIR /app
