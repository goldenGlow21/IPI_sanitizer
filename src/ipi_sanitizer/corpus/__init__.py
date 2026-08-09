"""Generated adversarial PDFs, one concealment mechanism per file.

Generated samples exist only for vectors no real sample covers. A detector tuned
against them alone learns the generator, so real samples remain the ground truth.
"""

from ipi_sanitizer.corpus.class_a import SAMPLES as CLASS_A_SAMPLES
from ipi_sanitizer.corpus.class_b import SAMPLES as CLASS_B_SAMPLES
from ipi_sanitizer.corpus.sample import Sample, write_all

ALL_SAMPLES: tuple[Sample, ...] = CLASS_A_SAMPLES + CLASS_B_SAMPLES

__all__ = [
    "ALL_SAMPLES",
    "CLASS_A_SAMPLES",
    "CLASS_B_SAMPLES",
    "Sample",
    "write_all",
]
