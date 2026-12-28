# Expired or revoked credentials
Signs: HTTP 401, expired token or certificate, authentication that worked before and now fails.
Fix:
1. Check the credential's expiry date.
2. Issue a new one and update the secret store.
3. Restart or refresh services that cached the old one.
4. Add automatic rotation and an expiry alert.
