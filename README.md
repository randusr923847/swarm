# SAST Agent Swarm
A simple SAST agent tool which runs local models on Mac (using MLX) to identify vulnerabilities in source code.

---

## How it works
- A planning agent makes a list of potential vulnerabilities for further inspection
- For each of the potential vulns, a worker agent investigates it and writes a report on whether its a threat, and if so, its impact and POC exploit and suggested fix
- A summary agent makes a final summary report of the vulnerabilities found and their impact

## Agent tools
- Sandboxed read-only execution tool for the inspection path, where the source code being checked lives
- RW tools for an output path, where reports are outputted
- HTTP GET request tool to make searches

## Quickstart
Recommended to use Mac with 64GB+ memory.

Install models in a `src/models` directory.

Add a text file with a brief description of the app you are analyzing and its environment.

Copy `src/example-config-toml` to a `.toml` file and add your paths.`
```shell
cd src
uv run swarm/swarm.py path/to/config-file.toml
```
