"""
Environmental Severity Scoring & Remediation Recommendations
=============================================================
Computes a 0-100 plastic pollution severity score and level (Low / Medium / High)
from three quantitative signals:
  1. Item count (total detected plastic debris objects)
  2. Plastic type hazard weights (persistence, fragmentation & entanglement risk)
  3. Approximate spatial density (total normalized bounding-box coverage of frame)
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from ..models.schemas import DetectionItem

# Ecological hazard weight per canonical plastic class
# Higher weights reflect marine entanglement, fragmentation into microplastics,
# and wildlife ingestion risks.
CLASS_HAZARD_WEIGHTS: Dict[str, float] = {
    "fishing_net": 1.8,     # Ghost gear — severe marine entanglement hazard
    "polythene_bag": 1.5,   # Thin film — ingestion & rapid fragmentation
    "plastic_bag": 1.5,     # Carrier bag — wildlife choking & dispersal hazard
    "styrofoam": 1.5,       # EPS foam — fragments into persistent micro-beads
    "straw": 1.2,           # Single-use straw — ingestion hazard
    "wrapper": 1.1,         # Multi-layer food/snack film — high dispersal
    "plastic_bottle": 1.0,  # Rigid PET — long-term macro-plastic persistence
    "other_plastic": 1.0,   # Cups, utensils, rigid containers
    "bottle_cap": 0.9,      # Small rigid cap — coastal ingestion hazard
}

# Fallback weights if keyed by display category name
DISPLAY_CATEGORY_WEIGHTS: Dict[str, float] = {
    "Fishing nets": 1.8,
    "Polyethylene carrier bags": 1.5,
    "Expanded polystyrene (EPS)": 1.5,
    "Straws & micro-cutlery": 1.2,
    "Food & snack wrappers": 1.1,
    "Plastic bottles": 1.0,
    "Other plastics": 1.0,
}


@dataclass(frozen=True)
class SeverityResult:
    score: int
    label: str
    area_density: float
    weighted_hazard: float


def _estimate_area_density(detections: List[DetectionItem]) -> float:
    """
    Estimate approximate frame coverage (0.0 to 1.0) using bounding-box area.
    Uses a capped sum with mild overlap dampening so densely packed debris piles
    approach 1.0 without exceeding it.
    """
    if not detections:
        return 0.0
    raw_area_sum = sum(
        max(0.0, d.box.width) * max(0.0, d.box.height) for d in detections
    )
    # Soft saturation: accounts for partial overlap between adjacent boxes
    density = min(1.0, raw_area_sum / (1.0 + 0.35 * max(0.0, raw_area_sum - 0.3)))
    return round(density, 4)


def calculate_severity(
    detections: List[DetectionItem],
    avg_confidence: float,
) -> SeverityResult:
    """
    Calculate plastic pollution severity score (0-100) and level (Low/Medium/High).

    Scoring formula (100 points total):
      - Weighted Hazard Load (0-45 pts): min(45, sum(class_weight) * 6.5)
      - Spatial Density (0-35 pts):      min(35, (area_density ** 0.65) * 65)
      - Volume & Confidence (0-20 pts):  min(12, count * 1.5) + avg_confidence * 8
    """
    count = len(detections)
    if count == 0:
        return SeverityResult(score=0, label="Low", area_density=0.0, weighted_hazard=0.0)

    weighted_sum = 0.0
    for det in detections:
        key = det.rawCategory.lower().strip().replace(" ", "_")
        weight = CLASS_HAZARD_WEIGHTS.get(
            key, DISPLAY_CATEGORY_WEIGHTS.get(det.category, 1.0)
        )
        weighted_sum += weight

    area_density = _estimate_area_density(detections)

    hazard_component = min(45.0, weighted_sum * 6.5)
    density_component = min(35.0, (area_density ** 0.65) * 65.0)
    volume_conf_component = min(12.0, count * 1.5) + (max(0.0, min(1.0, avg_confidence)) * 8.0)

    total_score = int(round(hazard_component + density_component + volume_conf_component))
    total_score = max(1, min(100, total_score))

    if total_score >= 65 or count >= 8 or area_density >= 0.35:
        label = "High"
    elif total_score >= 30 or count >= 3 or area_density >= 0.12:
        label = "Medium"
    else:
        label = "Low"

    return SeverityResult(
        score=total_score,
        label=label,
        area_density=area_density,
        weighted_hazard=round(weighted_sum, 2),
    )


def generate_recommendations(
    category_counts: Dict[str, int],
    severity: SeverityResult,
) -> Tuple[List[str], str]:
    """Generate targeted environmental remediation guidance from detected categories and density."""
    recommendations: List[str] = []
    total = sum(category_counts.values())

    bottles = category_counts.get("Plastic bottles", 0)
    bags = category_counts.get("Polyethylene carrier bags", 0)
    wrappers = category_counts.get("Food & snack wrappers", 0)
    straws = category_counts.get("Straws & micro-cutlery", 0)
    eps = category_counts.get("Expanded polystyrene (EPS)", 0)
    nets = category_counts.get("Fishing nets", 0)
    other = category_counts.get("Other plastics", 0)

    if nets > 0:
        recommendations.append(
            f"Critical marine gear hazard: {nets} fishing net/line item(s) detected. Dispatch specialized ghost-gear retrieval to prevent wildlife entanglement."
        )
    if bags > 0:
        recommendations.append(
            f"Identified {bags} plastic/polythene bag(s). High choking and microplastic fragmentation risk: prioritize immediate manual pickup."
        )
    if eps > 0:
        recommendations.append(
            f"Identified {eps} expanded polystyrene (styrofoam) item(s). Collect carefully before mechanical breakup disperses micro-beads."
        )
    if bottles > 0:
        recommendations.append(
            f"Identified {bottles} plastic bottle(s). Recover for PET recycling and inspect nearby storm drains or collection points."
        )
    if wrappers > 0 or straws > 0:
        recommendations.append(
            f"Identified {wrappers + straws} lightweight wrapper/straw item(s). Install fine-mesh litter traps and covered waste bins nearby."
        )
    if other > 0:
        recommendations.append(
            f"Identified {other} rigid plastic/cap/cup item(s). Sort recyclable polymers during site remediation."
        )

    if total == 0:
        recommendations.append(
            "No macro-plastic debris detected at the active confidence threshold. Continue periodic environmental monitoring."
        )
    elif severity.label == "High":
        recommendations.append(
            f"High pollution density ({severity.area_density * 100:.1f}% frame coverage): schedule immediate multi-person cleanup intervention."
        )
    elif severity.label == "Medium":
        recommendations.append(
            f"Moderate pollution load ({severity.area_density * 100:.1f}% frame coverage): schedule targeted cleanup within 48 hours."
        )

    impact_desc = (
        f"Detected {total} plastic debris item(s) covering ~{severity.area_density * 100:.1f}% of the surveyed frame "
        f"(hazard weight {severity.weighted_hazard:.1f}), yielding a {severity.label.lower()} severity index ({severity.score}/100)."
        if total > 0
        else "Clean surveyed profile. Zero macroscopic plastic contaminants detected."
    )

    return recommendations, impact_desc
