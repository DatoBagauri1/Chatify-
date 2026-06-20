from rest_framework.throttling import SimpleRateThrottle


class BotChatThrottle(SimpleRateThrottle):
    """Rate-limit the public message endpoint per IP address per bot slug.

    Keying on IP+slug means one high-traffic bot cannot starve another.
    Reads the rate from DEFAULT_THROTTLE_RATES["chat_message"] at request
    time so that test overrides via pytest-django's settings fixture work.
    """
    scope = "chat_message"

    def get_rate(self):
        from rest_framework.settings import api_settings
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def get_cache_key(self, request, view):
        slug = view.kwargs.get("slug", "unknown")
        ident = self.get_ident(request)
        return self.cache_format % {
            "scope": self.scope,
            "ident": f"{ident}-{slug}",
        }
