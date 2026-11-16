from fastapi import APIRouter

from schemas import SpeciesPresetResponse
from species_presets import SPECIES_PRESETS

router = APIRouter()


@router.get("/api/species-presets", response_model=list[SpeciesPresetResponse])
def get_species_presets():
    return SPECIES_PRESETS
