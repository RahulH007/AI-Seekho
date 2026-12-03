# Stepwise

Stepwise is a Class 10 maths tutor for linear equations in one variable. It reads a student's notebook photo, marks the first line that changes the equation's solution, and asks the student to repair that line. If the student stays stuck, it offers a more specific prompt and then a smaller practice problem before returning to the original equation.

## Run locally

Use Python 3.10 or newer. The prototype has no third-party Python dependencies. Start it from the project folder.

```powershell
python -m app.web
```

On Windows, you can use `./venv/Scripts/python.exe -m app.web` if you already have a local `venv`. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in a browser. Use `--port 8001` if port 8000 is occupied.

### Read uploaded photos

Set `GEMINI_API_KEY` in the shell you use to start the app. This example uses PowerShell.

```powershell
$env:GEMINI_API_KEY = 'your-key'
python -m app.web
```

Set `GEMINI_MODEL` to override the default, `gemini-3.5-flash-lite`. The app sends JPG, PNG, or WebP images up to 6 MB to Gemini for transcription and does not save uploads locally. Keep keys out of source control. Both bundled examples and manual entry work without a key. [Gemini image input documentation](https://aistudio.google.com/docs/image-understanding) · [Gemini model documentation](https://aistudio.google.com/docs/models)

## Try both student paths

Watch the [captioned demo video](demo/stepwise-demo.mp4) for the quick correction and the guided practice paths.

The examples use illustrations of notebook work and start from known transcriptions so reviewers can try the tutoring flow offline.

1. **Keeping both sides balanced.** Choose the example and click **Check my steps**. Rewrite `3x = 25` as `3x = 15`. Enter `x = 5` to finish.
2. **Multiplying negative numbers.** Choose the second example and click **Check my steps**. Submit `−2x − 6 = 10` twice to see the tutor adapt. Answer `8` in the smaller practice problem, then enter `−2x + 6 = 10` and `x = −2`.

## Approach

Gemini transcribes the original equation and the student's lines. The student confirms or edits them while viewing the photo. The algebra verifier compares consecutive equations with exact rational arithmetic, accepting equivalent rewrites and skipped steps. Tutoring prompts use the verified transition and the student's response. The prompt templates ask for a single next move and keep the final answer out of the hint.

The tutor supports one equation per line, one variable, brackets, and constant denominators. Multiple problems, nonlinear terms, and equations with no unique solution are outside the current scope.

## Tests and credits

```powershell
python -m unittest discover -s tests -v
```

Tests cover equivalent steps, the earliest incorrect transition, adaptive hints, photo validation, and the HTTP flow with a stubbed transcription service. The server and verifier use the Python standard library. No external source code or third-party Python packages are bundled. Google Gemini provides the optional photo transcription service.
