# AI Incident-Response Assistant

When a cloud app fails, this reads the logs, finds the likely cause, and posts the evidence and a suggested fix to Slack.

```
Demo API (Lambda) -> CloudWatch Logs -> Diagnoser (Lambda) -> Gemini or Bedrock
                                              |
                                              +-> Slack
```

## Results

| Metric | Value |
|---|---|
| Accuracy on 15 labelled incidents | _run the evaluation and fill in_ |
| Median diagnosis time | _run the evaluation and fill in_ |

The demo failures are simulated: the app writes the logs a real failure would leave.

## Setup

You need an AWS account, Python 3, the AWS CLI, the AWS SAM CLI and a Slack workspace.

1. **Billing alert:** in AWS Billing, create a small monthly budget with an email alert.
2. **Sign in:** configure the AWS CLI with an IAM user or IAM Identity Center, not the root user. Check it with `aws sts get-caller-identity`.
3. **Slack:** at api.slack.com/apps create an app, turn on Incoming Webhooks, add one to a channel, and copy its URL. Treat the URL like a password.
4. **Choose an LLM.** `LlmProvider` can be:
   - `gemini` (default): create an API key at aistudio.google.com/apikey.
   - `bedrock`: check that your account has access first. New accounts can have a daily token quota of 0.
     ```
     aws bedrock-runtime converse --region us-east-1 --model-id us.amazon.nova-2-lite-v1:0 --messages "role=user,content=[{text=hi}]"
     ```
5. **Deploy:**
   ```
   sam deploy --guided --stack-name incident-assistant --region us-east-1 --capabilities CAPABILITY_IAM
   ```
   Paste the webhook URL and Gemini key when asked. For Bedrock, leave the key empty. Answer `y` when warned that the orders API has no authentication; it is a rate-limited demo. No `sam build` is needed, as there are no extra packages.

## Try it

Open the `OrdersUrl` from the deploy output with one of these added:

`?fail=db_timeout` `?fail=bad_deploy` `?fail=memory_leak` `?fail=dependency_down` `?fail=expired_credentials`

A Slack message should follow shortly. If not, check the diagnoser's logs:

```
sam logs --stack-name incident-assistant --name DiagnoserFunction --region us-east-1
```

## Test and measure

```
pip install boto3 pytest
python -m pytest
```

The tests run offline. The evaluation makes 15 real LLM calls. Use the provider you deployed:

```
# Windows PowerShell, Gemini
$env:LLM_PROVIDER="gemini"
$env:GEMINI_API_KEY="your-key"
python eval/run_eval.py

# Windows PowerShell, Bedrock
$env:LLM_PROVIDER="bedrock"
$env:AWS_DEFAULT_REGION="us-east-1"
python eval/run_eval.py
```

On Mac or Linux, use `export NAME=value` instead of `$env:NAME="value"`.

## Design choices

- **Whole request as context.** The ERROR line starts the workflow, then the Lambda fetches every log line with the same request ID.
- **Checked output.** The category must be on a fixed list, and quoted evidence must appear in the logs. Otherwise confidence drops to low.
- **Logs are untrusted.** The prompt tells the model to ignore instructions in logs, and one evaluation case tests this.
- **Swappable LLM.** One setting switches between Gemini and Bedrock; the prompt and checks stay the same.
- **Retries.** Slow or busy LLM calls are tried up to three times, within the Lambda time limit.
- **Suggest only.** The assistant has no permission to change anything. A human applies the fix.
- **Runbooks in the prompt.** Five short files fit easily. With hundreds, I would add retrieval (RAG).

## Limits and next steps

- A burst of failures sends one message per request. Next: group duplicates using DynamoDB.
- The webhook and Gemini key are Lambda environment variables. Next: move them to Secrets Manager.
- Add an approval button, then retrieval for larger runbook sets.

## Clean up

```
sam delete --stack-name incident-assistant --region us-east-1
```
