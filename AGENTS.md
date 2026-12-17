# Use WhyLedger in this repository

One repository has one ledger. Use the WhyLedger MCP tools when they are already connected. Otherwise, run the shell commands below from the repository root.

## Install or update

Check for `whyledger` in the current environment. For a published WhyLedger release, install or update from PyPI in a virtual environment.

```sh
python -m pip install --upgrade "whyledger>=0.1.1"
```

WhyLedger includes MCP support starting with version 0.1.1. Use the packaged release only once WhyLedger is published on the project's official PyPI page. For an unreleased checkout, install the supplied source directory with `python -m pip install /path/to/WhyLedger`. Use the selected environment's Python and WhyLedger executables.

## Use the ledger

- **Save** only when the user asks. Call `save_exchange` with the original prompt and response, the conversation date as `YYYY-MM-DD`, and the optional original source URL. Ask for the date if it is missing. From the shell, send those fields as a JSON object to `whyledger save-exchange` on stdin. Each successful save includes an embedding.
- **Search** with `search_exchanges`. Use keyword mode for names and exact terms, or hybrid mode for paraphrases. From the shell, run `whyledger search-exchanges "<query>"` and add `--mode hybrid` when useful.
- **List** by omitting the query. The tool returns recent exchanges by original conversation date, newest first. Use `limit` and `offset` to see more. Use `limit=0` for counts only.
- **Interpret** the original prompt and response, then cite the date and source for any confirmed decision you report. Later drafts and open questions provide context. A newer explicit confirmation can supersede an older one within the same scope.
