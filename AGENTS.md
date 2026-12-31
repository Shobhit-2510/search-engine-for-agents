
# AGENTS.md

## 1. Project Goal

Build a lightweight search engine for AI agents as part of the Produck Quackathon.

The main objective is to help AI agents retrieve the most relevant information from documents quickly and accurately.

Focus on solving the assigned blockers. Avoid unnecessary features and complexity.

## 2. Team Structure

Two developers are working on separate blockers:

- Blocker 1: Heading-aware document slicing and BM25 search.
- Blocker 7: Implemented independently by the second developer.

Rules:
- Keep both blockers modular and independent.
- Do not modify another developer's module without permission.
- Do not overwrite or delete another developer's work.
- Coordinate before modifying shared files.
- Keep integration in mind while developing independently.

## 3. Project Architecture

Use this structure:

```text
produck-quackathon/
│
├── AGENTS.md
├── README.md
├── requirements.txt
│
├── blocker-1/
│   
│
├── blocker-7/
│
├── data/
│   └── sample_documents/
│
└── tests/
```

Rules:
- Each blocker owns its own implementation.
- Each module should have a README explaining its purpose and usage.
- Keep shared datasets in the root data/ directory.
- Do not create duplicate datasets inside multiple modules.
- Keep generated outputs separate from source code.

## 4. Technology Rules

- Primary programming language: Python.
- Use simple, readable and maintainable code.
- Prefer established libraries over reinventing existing functionality.
- Avoid unnecessary dependencies.
- Do not introduce complex frameworks without approval.
- Follow Python PEP 8 conventions.
- Use type hints where useful.
- Document every function completely in its docstring, explaining the algorithm/behavior, arguments (`Args`), return values (`Returns`), and examples where helpful.
- Keep functions short (aim for ~10–20 lines); decompose longer logic into focused helper functions.
- Add clear inline comments inside longer or complex code blocks to explain non-obvious steps.
- Handle errors properly.

## 5. Coding Agent Workflow

Before coding:

1. Read this AGENTS.md.
2. Inspect only the files relevant to the task.
3. Understand the existing implementation.
4. Prepare a short implementation plan.
5. List the files that need to be created or modified.
6. Wait for approval before major changes.

While coding:

- Make the smallest changes necessary.
- Reuse existing working code.
- Do not rewrite unrelated files.
- Do not add unrequested features.
- Do not create duplicate files or datasets.
- Do not install dependencies without explaining why.
- Do not modify another blocker's implementation.

After coding:

1. Run relevant tests.
2. Fix errors introduced by your changes.
3. Report the files created or modified.
4. Explain how to run the implementation.
5. Mention anything that remains untested.

## 6. Token Efficiency

To reduce unnecessary coding-agent token consumption:

- Never read the entire repository without a reason.
- Inspect only relevant files.
- Do not repeatedly read unchanged files.
- Do not print entire files when a short summary is sufficient.
- Avoid lengthy explanations.
- Do not repeat project requirements unnecessarily.
- Prefer concise implementation plans and reports.
- Do not explore unrelated features.
- Ask before making major architectural changes.

## 7. Blocker 1 Scope

Blocker 1 focuses on:

1. Heading-aware document slicing.
2. BM25-based keyword search.
3. Retrieving relevant document sections.
4. Testing retrieval quality.

Keep these modules separate:

- heading-aware-slicing/
- bm25-search/

Do not implement embeddings, vector databases, neural reranking or advanced agent features unless explicitly requested.

## 8. Blocker 7 Scope

- The second developer owns Blocker 7.
- Follow the implementation requirements provided for Blocker 7.
- Keep its implementation inside blocker-7/.
- Do not assume its internal architecture.
- Do not modify Blocker 7 without the owner's approval.
- Document its inputs, outputs and dependencies for future integration.

## 9. Shared Data and Dependencies

- Store shared input documents in data/.
- Avoid duplicate datasets.
- Use one shared requirements.txt.
- Coordinate before adding, removing or upgrading shared dependencies.
- Keep temporary files, caches and virtual environments out of source control.
- Do not commit secrets, API keys or credentials.

## 10. Integration Rules

When both blockers are ready:

- Document the input and output of each module.
- Agree on common data formats.
- Integrate through clearly defined interfaces.
- Avoid tightly coupling the two implementations.
- Test each blocker independently before testing the combined system.
- Do not break working functionality during integration.

## 11. Testing Rules

- Write tests for important functionality.
- Test normal inputs and edge cases.
- Test error handling.
- Use small sample datasets for development.
- Run relevant tests after every significant change.
- Do not claim tests passed unless they were actually executed.

## 12. Definition of Done

A task is complete only when:

- Requested functionality is implemented.
- Code runs without relevant errors.
- Relevant tests pass.
- Existing functionality is not broken.
- No unnecessary files or dependencies were added.
- Usage instructions are documented.
- Changes are clearly reported.
