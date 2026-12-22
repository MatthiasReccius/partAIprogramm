# partAIprogramm

**Ask a question and compare what each party's election programme says about it, with verbatim, traceable quotes.**

Voting advice tools such as the Wahl-O-Mat cover federal, state and European elections, but they're often not available for municipal elections. Yet local politics is where party programmes are hardest to compare: they are long, unevenly structured and rarely covered in detail by the press.

partAIprogramm closes this gap for the 2025 municipal election in Dortmund. It is a retrieval-augmented generation (RAG) app for the programmes of SPD, CDU, Grüne, Linke, AfD, FDP and Die PARTEI. The interface is in German.

🔗 Live: https://sites.google.com/view/partaiprogramm

## What it does

You enter a question, for example *"Was planen die Parteien für den ÖPNV?"*, and choose which parties to compare. For each party, the app:

1. **retrieves** the most relevant passages from that party's programme, and only from that party's programme;
2. **summarises** the party's position on the question, using only those passages;
3. **shows the passages verbatim**, together with the section of the programme they come from.

## Design principle: every summary is traceable to its sources

Summarising political positions is a high-stakes use of LLMs: voters must be able to trust what they read, and that requires precise source attribution. For that reason, every statement in a summary points back to the passage it comes from, and those passages are shown verbatim right below it.

Rules in the generation prompt:

- Summarise only what is in the retrieved passages. Never add outside knowledge.
- **Never infer a party's position from missing passages.** No position in the retrieved text does not mean the party opposes something.
- Stay faithful to the details of the question, such as specific locations or districts.

## Architecture

```
question ──► per-party retrieval ──► verbatim quotes + section ──► grounded summary ──► HTML
             (one document per party)  (top-k passages)              (parallel, per party)
```

- **Corpus:** each programme is chunked, with its section title as metadata, and stored as one document per party in a Google Generative Language API semantic-retrieval corpus (`corpus.py`).
- **Retrieval:** queries run against each party's document separately, so a party's answer can't draw on another party's text (`retrieval.py`).
- **Generation:** a Gemini model summarises each party's quotes; the parties are processed in parallel (`rag.py`).
- **App:** FastAPI + Jinja2, deployed on Google Cloud Run (`serve/`, `boot.py`).

## Status and next steps

The app is live and was used during the 2025 campaign. Planned next:

- **Evaluation:** a gold set of questions with the relevant passages for each party, to measure retrieval quality and summary faithfulness (does each statement in a summary have support in a quoted passage?).
- English documentation of the corpus preprocessing.

## License

MIT © 2025 Matthias Reccius
