"""The git history of the acme-llm fixture.

The files under files/ are the state after the last commit. Each commit lists the files it adds or edits.

The story: Acme Outfitters shipped its help assistant with prompt v3, wrote a rubric and an offline eval, tried three
chunkings, and then wrote prompt v4, which drops the returns line to make answers shorter. Everything here is
fictional.
"""

LENA = ("Lena Javorac", "lena.javorac@example.com")
OGNJEN = ("Ognjen Brestić", "ognjen.brestic@example.com")

COMMITS = [
    {
        "date": "2026-09-08T10:15:00+02:00",
        "author": LENA,
        "message": "Acme Help: the answer prompt v3",
        "add": [".gitignore", "README.md", "prompts/answer-v3.md"],
    },
    {
        "date": "2026-10-02T14:40:00+02:00",
        "author": OGNJEN,
        "message": "The rubric and the chunkings of the retrieval test",
        "add": ["evals/rubric.md", "retrieval/configs.md"],
    },
    {
        "date": "2026-11-18T09:30:00+01:00",
        "author": LENA,
        "message": "Prompt v4: shorter, warmer answers",
        "add": ["prompts/answer-v4.md"],
    },
]
