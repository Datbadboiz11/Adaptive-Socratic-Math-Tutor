"""Prepare and activate the combined approved teaching snapshot at bootstrap."""
from importlib import metadata, util
import os
from pathlib import Path

from app.embeddings import DeterministicBootstrapEmbedder, LocalEmbedder
from app.kb_projection import ROOT, load_approved_batches, load_example_publications, load_profile, project_all
from app.kb_sync import sync_projection


def default_model_dir(profile):
    default = (ROOT / "artifacts/tooling/embedding-models"
               / "models--Qdrant--paraphrase-multilingual-MiniLM-L12-v2-onnx-Q/snapshots"
               / profile.revision)
    return Path(os.getenv("KB_MODEL_DIR", str(default)))


def _real_model_available(profile, model_dir):
    try:
        if any(util.find_spec(package) is None for package in profile.runtime_versions):
            return False
        if any(metadata.version(package) != expected for package, expected in profile.runtime_versions.items()):
            return False
        for name, expected in profile.files_sha256.items():
            path = model_dir / name
            if not path.is_file():
                return False
            import hashlib
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    return False
        return True
    except (ImportError, ModuleNotFoundError, metadata.PackageNotFoundError, OSError, ValueError):
        return False


def sync_runtime_snapshot(*, model_dir=None):
    source_profile = load_profile()
    model_dir = Path(model_dir) if model_dir else default_model_dir(source_profile)
    if _real_model_available(source_profile, model_dir):
        embedder = LocalEmbedder(source_profile, model_dir)
    else:
        embedder = DeterministicBootstrapEmbedder(source_profile)

    batches = load_approved_batches()
    examples = load_example_publications("all")
    projection = project_all(batches, embedder.profile, namespace="runtime", examples=examples)
    if len(projection.registry.concepts) != 40 or len(projection.chunks) != 280 or projection.blocked:
        raise ValueError("Combined approved runtime snapshot must contain 40 concepts and 280 teaching chunks")
    result = sync_projection(projection, embedder, activate=True)
    return {**result, "embedding_strategy": getattr(embedder, "strategy", embedder.profile.provider)}
