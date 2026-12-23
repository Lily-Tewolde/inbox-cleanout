# Gmail setup (OAuth)

The script talks to the Gmail API with your own Google Cloud OAuth client, so no one else's app ever sees your mail. It asks for one scope, `gmail.modify`: read, label, archive and trash. Google doesn't let that scope permanently delete anything, so the furthest the script can go is Trash.

1. Go to [console.cloud.google.com](https://console.cloud.google.com/) and create a project (any name).
2. **APIs & Services > Library**: search for Gmail API and click Enable.
3. **APIs & Services > OAuth consent screen**: pick External, fill in the app name and your email, and add yourself under Test users. You can leave it in Testing.
4. **Data Access** (or Scopes): add `https://www.googleapis.com/auth/gmail.modify`.
5. **Clients** (or Credentials) **> Create client > Desktop app**. Download the JSON.
6. Save it as `~/.config/inbox-cleanout/gmail-credentials.json` and lock it down:

   ```bash
   mkdir -p ~/.config/inbox-cleanout && chmod 700 ~/.config/inbox-cleanout
   mv ~/Downloads/client_secret_*.json ~/.config/inbox-cleanout/gmail-credentials.json
   chmod 600 ~/.config/inbox-cleanout/gmail-credentials.json
   ```

7. Install and run a dry run. A browser window opens once to sign in; the token is saved to `~/.config/inbox-cleanout/gmail-token.json`.

   ```bash
   pip install "./agent[gmail]"
   inbox-cleanout plan --config config.yaml --provider gmail --out plan.json
   ```

Keep both files out of git. The repo's `.gitignore` already ignores `*token*.json` and `*credentials*.json`, but keeping them outside the repo folder is safer still.

While the app is in Testing, Google expires the sign-in after 7 days, so the weekly sweep will ask you to sign in again. That's expected. To stop using the script, delete the token file and remove the app at [myaccount.google.com/permissions](https://myaccount.google.com/permissions).
