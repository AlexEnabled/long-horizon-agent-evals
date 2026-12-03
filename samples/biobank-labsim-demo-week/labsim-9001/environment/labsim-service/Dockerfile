FROM python:3.12-slim
RUN useradd -m -s /bin/bash labsim
COPY . /srv/labsim
RUN chown -R labsim:labsim /srv/labsim
USER labsim
WORKDIR /srv/labsim
EXPOSE 8080
CMD ["python3", "server.py"]
