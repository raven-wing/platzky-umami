"""Platzky Umami plugin — injects the Umami analytics script into the page head."""

from html import escape
from typing import Any
from uuid import UUID

from platzky.plugin.html_injector import HtmlInjectorPluginBase, PageSection
from platzky.plugin.plugin import ConfigPluginError
from pydantic import BaseModel, HttpUrl, ValidationError

CLOUD_SCRIPT_URL = "https://cloud.umami.is/script.js"

# Forwards Platzky "platzky:track" events to Umami. Umami's script is deferred, so events are
# queued until DOMContentLoaded (by then every deferred script has run and window.umami exists,
# or the script was blocked and the queue is dropped); later events go straight through.
TRACK_LISTENER = """\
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
</script>"""


class UmamiConfig(BaseModel):
    """Configuration model for the Umami plugin."""

    website_id: UUID
    script_url: HttpUrl = HttpUrl(CLOUD_SCRIPT_URL)


class UmamiPlugin(HtmlInjectorPluginBase):
    """Platzky plugin that injects the Umami analytics script into the page head."""

    accepted_page_sections: frozenset[PageSection] = frozenset({"head"})

    def __init__(self, config: dict[str, Any]) -> None:
        """Validate the plugin configuration."""
        super().__init__(config)
        try:
            self.umami_config = UmamiConfig.model_validate(config)
        except ValidationError as e:
            raise ConfigPluginError(str(e)) from e

    def get_head_html(self) -> str:
        """Return the Umami script tag and the platzky:track listener for the page head."""
        # website_id is a validated UUID, so it needs no escaping; script_url can legitimately
        # carry a query string, whose "&" must not be read as an HTML entity.
        src = escape(str(self.umami_config.script_url), quote=True)
        website_id = str(self.umami_config.website_id)

        script_tag = f'<script defer src="{src}" data-website-id="{website_id}"></script>'
        return "\n".join(
            ("<!-- Umami Analytics -->", script_tag, TRACK_LISTENER, "<!-- End Umami Analytics -->")
        )
