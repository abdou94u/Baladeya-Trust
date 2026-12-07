# n8n — workflow d'alerte Baladiya-Trust

1. Démarrer n8n : `docker compose up -d n8n` (ou `npx n8n`).
2. Ouvrir http://localhost:5678, créer le compte local.
3. Importer `n8n/baladiya_workflow.json` (menu **Workflows → Import from File**).
4. Activer le workflow. Le webhook est `POST http://localhost:5678/webhook/baladiya`.

Payload attendu :

```json
{"project_code": "PROP-1002", "text": "route en retard"}
```

Le workflow se connecte à l'API Django (`/api/auth/token/`), lance l'agent
(`/api/agent/run/`), puis branche sur `policy_ok` :

- `true`  → notification de succès ;
- `false` → notification d'escalade.

Côté Django, `N8N_WEBHOOK_URL` (défaut vide) permet de pousser chaque
événement SSE vers ce webhook. Dans Docker Compose, la variable vaut
`http://n8n:5678/webhook/baladiya`.
