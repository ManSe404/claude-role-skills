# Applying the scope decision and checking the docs

Use the profile's `language.docs` for heading checks. The draft record names the template for each file.
Check notebook sources with `project`, `vision`, `component`, `runtime`, `personal-data`, `risks`, `madr`
or `dec`. Select `adr` for a legacy draft. Other document kinds keep their own templates.

1. Match each accepted action to the worktree at the draft's revision. A new source, a changed source or
   an occupied destination needs a revised proposal if the accepted action would overwrite or remove it.
   Verify each merge destination was accepted. A declined row keeps its source. An accepted ADR is immutable
   even when fixing a link. Report a conflict that requires changing one and return it to the drafting step.
2. For a docs set, apply accepted rows and drafts. Before building, copy that resulting `docs/` to a scratch
   repository and preview generation there. Compare the outputs with the scope decision, including an
   existing hand-authored index and obsolete generated flow files. If the preview would delete a file left
   in the worktree or overwrite an output outside scope, stop before running the generator in the worktree.
3. Build with `docs_page.py WORKTREE`, then validate with `docs_page.py check WORKTREE`. Use the same pair
   for a single-document change to a marked notebook. For any other single-document change with a `docs/`
   directory, run the read-only notebook check. Each nonzero exit fails the doc gate. Record every warning
   with file, line, code and message.
4. Check the changed templated drafts and run `doc_links.py WORKTREE` after generation. Check incoming links
   from retained documents as well as links in the drafts. Compare with the base scan. Fix introduced broken
   links, missing anchors and machine paths within scope. Record any pre-existing failures separately.
5. Record mechanical fixes in `decisions`. For a change of meaning or scope, return the draft for approval.
   Commit accepted changes together with the generated files only after the doc gates pass. Re-run them
   with the repository gates and include the commands, results and warnings in the executor record.
