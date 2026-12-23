# Outlook setup (Microsoft Graph)

The script uses your own app registration and asks for one permission, `Mail.ReadWrite` (no `Mail.Send`). It moves mail to Archive or Deleted Items and sets categories, flags stay as they are, and it never calls Graph's delete endpoint.

1. Go to the [Microsoft Entra admin center](https://entra.microsoft.com/) and sign in with the account that owns the mailbox. A personal Outlook.com account works.
2. **App registrations > New registration.** Name it anything. Supported account types: "Accounts in any organizational directory and personal Microsoft accounts". No redirect URI.
3. Copy the **Application (client) ID**.
4. **Authentication > Advanced settings > Allow public client flows: Yes.** Save. (This is what lets the script sign in with a device code.)
5. **API permissions > Add a permission > Microsoft Graph > Delegated > Mail.ReadWrite.** Remove anything else it added except `User.Read`.
6. Install and run a dry run. It prints a code and a link; open the link, enter the code and sign in. The token is cached at `~/.config/inbox-cleanout/outlook-token.json`.

   ```bash
   pip install "./agent[outlook]"
   export INBOX_CLEANOUT_OUTLOOK_CLIENT_ID=<your client ID>
   inbox-cleanout plan --config config.yaml --provider outlook --out plan.json
   ```

How Outlook maps onto the tool:

| Tool | Outlook |
|---|---|
| thread | conversation |
| label | category |
| starred | flagged |
| archive | move to the Archive folder |
| trash | move to Deleted Items (your sent copies stay in Sent Items) |

To stop using it, delete the token file and remove the app under [account.live.com/consent/Manage](https://account.live.com/consent/Manage) (personal accounts) or My Apps (work accounts).
