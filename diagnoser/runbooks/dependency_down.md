# External service unavailable
Signs: HTTP 5xx, refused connections or timeouts from another company's or team's service.
Fix:
1. Check that service's status page.
2. Turn on the fallback or queue requests for later.
3. Use a circuit breaker so retries do not overload it.
4. Contact the service's owner if it continues.
