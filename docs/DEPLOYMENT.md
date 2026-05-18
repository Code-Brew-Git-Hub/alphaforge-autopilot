# Deployment

The repository includes a root Dockerfile.

Build:

```bash
docker build -t alphaforge-autopilot .
```

Run mock:

```bash
docker run --rm -v $(pwd)/storage:/data alphaforge-autopilot agent --mode mock --cycles 1
```

Run API:

```bash
docker run --rm -p 8000:8000 -v $(pwd)/storage:/data alphaforge-autopilot api
```
