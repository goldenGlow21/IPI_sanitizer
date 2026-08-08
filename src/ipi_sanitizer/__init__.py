"""Removal of indirect prompt injection payloads from PDF documents.

A PDF has two audiences that disagree: a renderer paints one thing on the page,
a text extractor returns another. This package finds text concealed from the
first but not the second, and writes a copy of the file without it. It never
modifies its input. See README.md.
"""
