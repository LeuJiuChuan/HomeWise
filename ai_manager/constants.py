"""Values shared by every part of the AI manager."""
import logging

CRITERION_NAMES = ["town", "flat_type", "storey", "floor_area", "lease", "price"]
BINDING_CHOICES = CRITERION_NAMES + ["none"]

# Every file asks for the logger by the same name, so they all share one logger object.
logger = logging.getLogger("ai_manager")
