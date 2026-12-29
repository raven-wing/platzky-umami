# platzky-umami

Platzky plugin that injects the [Umami](https://umami.is) analytics script into the page
`<head>`. Umami is a privacy-focused, cookie-free analytics tool, so no consent banner is
needed for a default install.

## Installation

```sh
pip install platzky_umami
```

## Getting the website ID

In your Umami dashboard go to **Settings → Websites → Edit** for the site you want to track.
The **Website ID** is a UUID such as `1a2b3c4d-5e6f-4a8b-9c0d-1e2f3a4b5c6d`. It is public —
it ends up in the page source — so it is not a secret.

## Activation

Add the plugin to the `plugins` mapping in your Platzky database configuration. The key must
match the entry-point name declared in `pyproject.toml` (`umami`):

```json
{
    "plugins": {
        "umami": {
            "is_active": true,
            "config": {
                "website_id": "1a2b3c4d-5e6f-4a8b-9c0d-1e2f3a4b5c6d"
            },
            "allowed_page_sections": ["head"]
        }
    }
}
```

`allowed_page_sections` is the admin-side allowlist and is required: the engine injects only
the intersection of it and what the plugin declares. This plugin declares `head` only, so
omitting `allowed_page_sections` (or leaving it empty) loads the plugin but injects nothing.

That configuration renders into every page's `<head>`:

```html
<!-- Umami Analytics -->
<script defer src="https://cloud.umami.is/script.js" data-website-id="1a2b3c4d-5e6f-4a8b-9c0d-1e2f3a4b5c6d"></script>
<script>
(function () {
  var queue = [];
  function send(detail) { window.umami.track(detail.name, detail.props); }
  document.addEventListener("platzky:track", function (event) {
    if (queue) { queue.push(event.detail); } else if (window.umami) { send(event.detail); }
  });
  document.addEventListener("DOMContentLoaded", function () {
    var pending = queue;
    queue = null;
    if (window.umami) { pending.forEach(send); }
  });
})();
</script>
<!-- End Umami Analytics -->
```

## Configuration

| Key | Required | Default | Description |
|---|---|---|---|
| `website_id` | yes | — | Website ID from the Umami dashboard. Must be a UUID. |
| `script_url` | no | `https://cloud.umami.is/script.js` | Tracker script URL. Point it at your own instance when self-hosting. |

### Self-hosted Umami

```json
{
    "plugins": {
        "umami": {
            "is_active": true,
            "config": {
                "website_id": "1a2b3c4d-5e6f-4a8b-9c0d-1e2f3a4b5c6d",
                "script_url": "https://analytics.example.com/script.js"
            },
            "allowed_page_sections": ["head"]
        }
    }
}
```

An invalid `website_id` or `script_url` raises `ConfigPluginError` at startup rather than
shipping a broken script tag.

## Events

The plugin forwards every Platzky `platzky:track` event to Umami. Platzky dispatches these as a
`CustomEvent` on `document` with `detail: {name, props}`; the plugin's inline listener calls
`umami.track(name, props)` for each one. It forwards `detail` as-is and never modifies it. Keeping
personal data out of `props` is the job of whatever emits the event, as the Platzky contract
requires. The listener is always on and has no configuration.

Umami's script is loaded with `defer`, so `window.umami` may not exist when the first events are
dispatched. The listener queues events until `DOMContentLoaded` (by then all deferred scripts have
run, and Umami defines `window.umami` as soon as its script executes), then delivers them once, in
order. Later events are delivered immediately. If the Umami script is blocked (for example by an
ad blocker), queued and later events are dropped silently and nothing throws.

Umami truncates what it stores rather than rejecting it: event names to 50 characters, and event
data keys and string values to 500 characters each (nested objects are flattened into dotted
keys).

Umami sends each event with `fetch(..., {keepalive: true})`, so an event fired just before a
navigation (such as a link click) is normally still delivered. The plugin adds no transport of
its own. Only events dispatched before `DOMContentLoaded` and then followed by an immediate unload
could be lost.

### Content Security Policy

The listener is an inline `<script>`, so a strict CSP without `'unsafe-inline'` blocks it unless
you allow it with a hash or nonce. The plugin does not add a nonce; compute the `sha256` hash of
the inline script as rendered in your page and add it to `script-src`.

## Development

```sh
poetry install
make dev            # lint, then pyright
make lint-check     # CI gate
make coverage       # branch coverage, fails under 90%
```
