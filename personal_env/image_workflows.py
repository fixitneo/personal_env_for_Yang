"""ComfyUI prompt graphs. Names come from image settings, not from the model reply."""

from __future__ import annotations


def checkpoint_workflow(settings: dict, prompt: str, seed: int) -> dict:
    checkpoint = str(settings.get("checkpoint") or "").strip()
    if not checkpoint:
        raise ValueError("checkpoint 이름이 비어 있습니다.")
    width = int(settings.get("width") or 1024)
    height = int(settings.get("height") or 1024)
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": checkpoint}},
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": width, "height": height, "batch_size": 1},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": ["4", 1]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": str(settings.get("negative_prompt") or ""), "clip": ["4", 1]},
        },
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": int(settings.get("steps") or 20),
                "cfg": float(settings.get("cfg") or 7),
                "sampler_name": str(settings.get("sampler") or "euler"),
                "scheduler": str(settings.get("scheduler") or "normal"),
                "denoise": 1,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "personal_env", "images": ["8", 0]},
        },
    }


def flux_workflow(settings: dict, prompt: str, seed: int) -> dict:
    width = int(settings.get("width") or 1024)
    height = int(settings.get("height") or 1024)
    return {
        "10": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": settings.get("flux_unet"), "weight_dtype": "default"},
        },
        "11": {
            "class_type": "DualCLIPLoader",
            "inputs": {
                "clip_name1": settings.get("flux_clip_l"),
                "clip_name2": settings.get("flux_t5"),
                "type": "flux",
            },
        },
        "12": {"class_type": "VAELoader", "inputs": {"vae_name": settings.get("flux_vae")}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["11", 0]}},
        "5": {
            "class_type": "EmptySD3LatentImage",
            "inputs": {"width": width, "height": height, "batch_size": 1},
        },
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": int(settings.get("steps") or 4),
                "cfg": float(settings.get("cfg") or 1),
                "sampler_name": str(settings.get("sampler") or "euler"),
                "scheduler": str(settings.get("scheduler") or "simple"),
                "denoise": 1,
                "model": ["10", 0],
                "positive": ["6", 0],
                "negative": ["6", 0],
                "latent_image": ["5", 0],
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["12", 0]}},
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "personal_env", "images": ["8", 0]},
        },
    }


def build_workflow(settings: dict, prompt: str, seed: int) -> dict:
    kind = str(settings.get("workflow") or "checkpoint").lower()
    if kind == "flux":
        return flux_workflow(settings, prompt, seed)
    if kind == "checkpoint":
        return checkpoint_workflow(settings, prompt, seed)
    raise ValueError(f"unknown workflow: {kind}")
