"""The Blast Radius engine: a pure library (no web server, no database, no threads).

The CLI, the local server and the CI check all use it the same way:

    from blast_radius.engine.project import Project
    p = Project.from_folder("path/to/repo")
    report = p.what_if(files=["app/auth.py"])
"""
