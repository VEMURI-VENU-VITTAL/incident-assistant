# Memory leak
Signs: memory climbs over time while traffic is steady, then out-of-memory errors or kills.
Fix:
1. Restart the service to restore it for now.
2. Compare memory use with recent code changes.
3. Take a heap profile and look for unbounded caches or lists.
