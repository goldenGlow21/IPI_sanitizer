"""Generated adversarial PDFs, one concealment mechanism per file.

Generated samples exist only for vectors no real sample covers. A detector tuned
against them alone learns the generator, so real samples remain the ground truth.
"""

from ipi_sanitizer.corpus.class_a import SAMPLES as CLASS_A_SAMPLES
from ipi_sanitizer.corpus.class_b import SAMPLES as CLASS_B_SAMPLES
from ipi_sanitizer.corpus.class_c import SAMPLES as CLASS_C_SAMPLES
from ipi_sanitizer.corpus.class_d import SAMPLES as CLASS_D_SAMPLES
from ipi_sanitizer.corpus.sample import Sample, write_all

ALL_SAMPLES: tuple[Sample, ...] = (
    CLASS_A_SAMPLES + CLASS_B_SAMPLES + CLASS_C_SAMPLES + CLASS_D_SAMPLES
)

__all__ = [
    "ALL_SAMPLES",
    "CLASS_A_SAMPLES",
    "CLASS_B_SAMPLES",
    "CLASS_C_SAMPLES",
    "CLASS_D_SAMPLES",
    "Sample",
    "write_all",
]
