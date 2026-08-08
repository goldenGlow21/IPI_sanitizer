"""Removal of indirect prompt injection payloads from PDF documents.

An indirect prompt injection is text an attacker plants in a document so that a
model which later reads that document treats the text as instruction rather than
as data. In a PDF the payload survives review because the file has two audiences
that disagree: a renderer paints one thing on the page, and a text extractor
returns another. Everything this package does follows from that gap.

The package finds text that is concealed from the human audience but not from the
extractor, and writes a copy of the file without it. It identifies concealment
mechanisms, which are observable properties of the file, and never judges whether
a passage looks malicious.

The input file is never modified. See README.md for the design and its limits.
"""
