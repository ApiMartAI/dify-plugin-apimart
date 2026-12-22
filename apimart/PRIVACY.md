# APIMart chat plugin privacy notice

## Data collected and shared

Dify manages the APIMart API key you enter in its credential form. The plugin uses that key in an HTTPS authorization header to `api.apimart.ai`. When you save a model, the plugin reads the chat catalog visible to the key and checks the selected model locally. This step sends no conversation.

During generation, the plugin sends the model ID, system instructions, user and assistant text including conversation history, output token limit, streaming flag and any stop sequences to APIMart. APIMart may share the request content with the service that runs your selected model. Text can contain personal data. Submit only content that your organization permits these services to process. The plugin does not forward the Dify user ID or uploaded attachments. It does not contact an analytics service.

## Storage, logging and retention

The plugin uses request data in memory and creates no separate credential file, prompt database or usage history. Its error messages omit request headers, prompts and raw response bodies. Dify, hosting infrastructure, APIMart and upstream services can have their own storage, logging and retention practices. Consult your Dify operator, the [APIMart privacy policy](https://apimart.ai/privacy) and the applicable service terms before use.

## Control and contact

Remove the saved model credentials in Dify and revoke the dedicated key in APIMart to end access. These actions do not erase records already held by other services. Contact your Dify administrator about workspace data and support@apimart.ai about APIMart data or privacy requests.
