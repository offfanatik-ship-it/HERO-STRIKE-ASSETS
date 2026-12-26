# Map conversion workflow: Neon setup

## GitHub Secrets

Repository: Settings -> Secrets and variables -> Actions -> New repository secret.

Create these seven secrets (never commit their values):

- `NEON_ENDPOINT`: `https://br-nameless-rain-bhco6dxt.storage.c-10.eu-central-1.aws.neon.tech`
- `NEON_REGION`: `eu-central-1`
- `NEON_READ_ACCESS_KEY_ID`: access key ID for a dedicated `storage:read` credential
- `NEON_READ_SECRET_ACCESS_KEY`: matching read-only secret access key
- `NEON_WRITE_ACCESS_KEY_ID`: access key ID for a dedicated `storage:write` credential
- `NEON_WRITE_SECRET_ACCESS_KEY`: matching write-only secret access key
- `NEON_BUCKET`: `hero-strike-assets`

In Neon Console, open the project and the branch that owns the `hero-strike-assets` bucket, then open Storage / Object Storage credentials (S3 credentials). Under Settings -> Credentials, create two credentials on this branch: one with only `storage:read`, and one with only `storage:write`. Copy each credential's access key ID and secret into the corresponding GitHub Secrets. Neon credentials are branch-scoped; the read credential cannot write and the write credential cannot read, but each scope applies to all objects/buckets on that branch, not individual keys or prefixes. Do not paste credentials into chat, workflow YAML, repository files, or issue comments. If the console does not offer a dedicated credential with a restricted policy, treat the branch credential as broad branch-level access.

The endpoint and region above were returned by Neon for branch `br-nameless-rain-bhco6dxt`. Do not substitute a different branch's endpoint or credentials.

## Check that secrets are configured

Open Actions -> Convert and publish maps -> Run workflow. The first job step checks only whether each secret is non-empty and masks values using GitHub's `::add-mask::` command. It never prints credential contents. A missing value causes a clear error naming the missing secret mapping, not its value.

The workflow uses GitHub's `secrets.*` expressions only. It uses the read-only credential for source downloads and the write-only credential for uploads. The S3 client is configured with path-style addressing, which Neon requires. Source archives are downloaded from the bucket and generated objects are uploaded under `maps/<map_id>/`.

## Run and inspect

1. Open the repository Actions tab.
2. Select **Convert and publish maps to Neon**.
3. Choose **Run workflow** on branch `main`.
4. Open the run to inspect each step and logs.
5. Download **hero-strike-map-conversion-audit** from the run's Artifacts section.

The workflow is serialized with `cancel-in-progress: false`; a new run will wait rather than cancel an active conversion.

## Current fail-closed conversion gate

The source archives contain scene-level XML and many VOX assets. The XML-to-instance transform and PlayerSpawn mapping have not yet been validated against the actual scene schema. The current pipeline therefore performs secure source download and a detailed archive/GLB/XML inventory, but deliberately stops before publishing manifests or map outputs. It does not invent spawn transforms, scene placements, bounds, or LOD outputs. The Zone 9 GLB adapter can create provisional LOD meshes, but the workflow rejects publication until its scale/axes/spawn metadata are confirmed. VOX assets are parsed for format validation, but no complete map is assembled until the XML scene adapter is verified.

This is intentional: no source GLB is relabelled as high/medium/low/collision, and no incomplete manifest is uploaded. After the scene adapter and real spawn data are validated, the pipeline can be enabled for final GLB generation and publication.

## Permission scope note

Neon supports separate `storage:read` and `storage:write` credential scopes. This workflow uses two credentials so download and upload capabilities are separated. Neon credentials are branch-scoped and apply across the branch's buckets/objects; they cannot be restricted to only the three source keys and `maps/` prefix. Use a dedicated branch for the pipeline where practical, and rotate credentials if exposed.
