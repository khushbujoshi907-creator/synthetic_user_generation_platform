"""Module 4: psychological profiling for synthetic personas.

Backward compatible with the original interface: ``generate_psychology``
still returns ``risk_taking``, ``price_sensitivity``, ``brand_loyalty`` and
``technology_adoption`` as ``'low' | 'medium' | 'high'``.

Changes from the original implementation:
* ``seed`` is now honoured (the original ignored it and used the global RNG).
* ``persona`` now conditions the result through Big Five (OCEAN) priors
  instead of independent coin flips (see ``modules.psychometrics``).
* Additional simulated traits are returned: ``trust_level``,
  ``impulse_buying``, ``purchase_motivation``, ``big_five`` and
  ``trait_scores`` (0-1 numeric scores for analytics and ML features).
"""

from modules.psychometrics import build_psychological_profile


def generate_psychology(persona=None, seed=None):
    if persona is not None and not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary")
    return build_psychological_profile(persona, seed=seed)


if __name__ == "__main__":
    from pprint import pprint

    pprint(generate_psychology({"occupation": "software engineer", "age": 27,
                                "interests": ["Technology", "Gaming"],
                                "income_range": "50000-80000"}, seed=1))
