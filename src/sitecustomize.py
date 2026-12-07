try:
    import palladium_appstore

    palladium_appstore.install()
except Exception as error:
    try:
        print(f"[palladium-appstore] failed to start: {error!r}")
    except Exception:
        pass
