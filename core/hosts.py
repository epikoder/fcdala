from django_hosts import patterns, host

host_patterns = patterns(
    "",
    host(r"admin", "core.urls_admin", name="admin"),
    host(r"www", "core.urls_main", name="www"),
    host(r"", "core.urls_main", name="main"),
)
