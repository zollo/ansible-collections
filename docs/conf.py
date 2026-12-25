"""Sphinx settings, reduced from the project that `antsibull-docs sphinx-init` generates."""

project = "zollo Ansible collections"
copyright = "Joe Zollo"
title = html_short_title = "zollo Ansible collections"

extensions = ["sphinx.ext.intersphinx", "sphinx_antsibull_ext"]
intersphinx_mapping = {
    "python3": ("https://docs.python.org/3/", None),
    "ansible": ("https://docs.ansible.com/projects/ansible/latest/", None),
}

default_role = "any"
nitpicky = True
highlight_language = "YAML+Jinja"
pygments_style = "ansible"

html_theme = "sphinx_ansible_theme"
html_show_sphinx = False
html_use_index = False
html_copy_source = False
