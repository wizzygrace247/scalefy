import tempfile



def create_temp_workspace(prefix: str = "scauditor_"):
    """..."""
    temp_workspace = tempfile.mkdtemp(prefix=prefix)
    return temp_workspace
