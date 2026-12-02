"""Sélection explicite des services. Aucun repli automatique en simulation."""
def services(mode='reel'):
    if mode=='demo':
        import demo_ro
        return demo_ro,demo_ro.run_pipeline
    import data_handler
    if mode=='backend':
        from demo_ro import run_pipeline
    elif mode=='reel':
        from pipeline import run_pipeline
    else:
        raise ValueError('Mode inconnu')
    return data_handler,run_pipeline
