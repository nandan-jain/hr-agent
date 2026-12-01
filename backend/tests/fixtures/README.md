Widget CLI
==========

A small command-line tool for managing widgets. It talks to the Widget API and caches
results locally so repeated commands are fast.

Installation
------------

Install it with pip. Python 3.11 or newer is required.

```bash
pip install widget-cli
# check the install
widget --version
```

## Usage

Create a widget, then list everything you own:

```python
from widget import Client

client = Client(token="...")
client.create(name="first", size=3)

# Headings inside code blocks are not headings
for w in client.list():
    print(w.name, w.size)
```

### Options

- `--json` prints machine-readable output.
- `--quiet` hides progress bars. Errors are still shown.
- `--profile NAME` uses a named profile from the config file.

## Configuration

| Key | Default | Description |
|-----|---------|-------------|
| token | none | API token used for every request |
| cache_dir | ~/.widget | Where responses are cached |
| timeout | 30 | Request timeout in seconds |
| retries | 3 | Retries on network errors |
| region | eu | API region closest to you |
| color | auto | Colored output: auto, always or never |
| pager | less | Pager used for long output |
| editor | vi | Editor opened by `widget edit` |

## License

MIT.
