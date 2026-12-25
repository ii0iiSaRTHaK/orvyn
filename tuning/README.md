# Orvyn Gemini tuning

The included dataset teaches text-only Guide Mode to return Orvyn's
`reply`, `playbook`, and `control_task` JSON fields. It contains 100
synthetic training conversations and 13 held-out conversations. The source is
`build_dataset.py`. Review the answers and expand the held-out set with
representative, permissioned examples before relying on the model in production.
The examples are authored suggestions and have not been validated by a user study.

## Prepare and check locally

From the repository root

```powershell
py -3.12 tuning/build_dataset.py
py -3.12 tuning/evaluate.py
py -3.12 -m unittest discover -s tests -v
```

The default evaluation is offline. The Vertex transport test runs when
`google-auth` is installed. The generated JSONL files are checked in so the
training and validation sets can be reviewed directly.

## Run a tuning job

Use a Google Cloud project with Vertex AI, an existing Cloud Storage bucket,
and working Application Default Credentials for the training process. Training,
storage and inference may incur charges. The script uploads `train.jsonl` and
`val.jsonl` to the bucket root and refuses to replace existing objects unless
`--overwrite` is supplied. Use a dedicated bucket for this job.

```powershell
py -3.12 -m pip install -r tuning/requirements.txt
$env:GOOGLE_CLOUD_PROJECT = "your-project-id"
$env:GOOGLE_CLOUD_LOCATION = "us-central1"
$env:MY_BUCKET = "your-dedicated-bucket"
py -3.12 tune_gemini_vertex.py --train-file tuning/train.jsonl --val-file tuning/val.jsonl
```

The script validates examples, uploads them, submits a Gemini 2.5 Flash tuning
job and waits for the result. Save the printed `TUNED_MODEL_ENDPOINT` resource
name. A stopped local process does not necessarily stop the remote job.

## Compare before activation

With the endpoint and runtime credentials available locally, the following
commands make real, potentially billable requests. The baseline uses the
existing Gemini or OpenAI environment configuration.

```powershell
$env:ORVYN_VERTEX_ENDPOINT = "projects/PROJECT/locations/LOCATION/endpoints/ENDPOINT"
py -3.12 tuning/evaluate.py --live both --limit 2
py -3.12 tuning/evaluate.py --live both
```

The evaluator reports exact playbook agreement and control-intent agreement.
These are limited signals. Review response usefulness, correctness and latency
on held-out cases as well. Compare both providers before enabling the tuned model.

## Existing Vercel deployment

The project owner can deploy the updated repository with root directory
`hosted`. The Python runtime uses `hosted/requirements.txt`. Keep the existing
Gemini configuration for screenshot requests and Control Mode. The owner can
enable tuned text Guide Mode by setting these server environment values for the
intended deployment environment and redeploying.

| Variable | Value |
| --- | --- |
| `ORVYN_AI_PROVIDER` | `vertex` |
| `ORVYN_VERTEX_ENDPOINT` | The full endpoint resource printed by the tuning job |
| `ORVYN_VERTEX_CREDENTIALS_JSON` | Google Cloud runtime credential JSON, if Application Default Credentials are unavailable |

The runtime identity must have access to invoke the tuned endpoint. Credential
values belong in the hosting environment, outside the repository. The project
owner must supply the actual endpoint and runtime credentials. The ordinary
`GEMINI_API_KEY` remains necessary for screenshot and Control Mode requests
when Gemini is the baseline provider.

Text Guide Mode uses Vertex when selected. Image requests and Control Mode
continue using the existing provider because this dataset is text-only.
There is no automatic fallback after a Vertex error. To return text chat to the
previous provider, remove `ORVYN_AI_PROVIDER` and redeploy.

After deployment, check the home page and `/api/chat` configuration response,
then send a text message, a screenshot message and a Control Mode request.
The configuration response alone does not verify inference. Also check voice
output separately if it is enabled.

Google's [supervised tuning guide](https://docs.cloud.google.com/gemini/platform/models/capabilities/tuning/supervised-tuning/use)
documents endpoint inference and the supported model settings.
