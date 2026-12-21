
from retrieval.relationship_validator import RelationshipValidator

validator = RelationshipValidator()

# Test 1: Gene-Gene relationship
result1 = validator.validate_relationship(
    {"relationship_type": "GENE_ASSOCIATED_WITH_GENE"},
    ["Entity", "Gene"],
    ["Entity", "Gene"],
)

# Test 2: Drug-Target relationship
result2 = validator.validate_relationship(
    {"relationship_type": "DRUG_ASSOCIATED_WITH_GENE"},
    ["Entity", "Drug"],
    ["Entity", "Target"],
)

# Test 3: Potential mismatch
result3 = validator.validate_relationship(
    {"relationship_type": "GENE_ASSOCIATED_WITH_GENE"},
    ["Entity", "Gene"],
    ["Entity", "Disease"],
)

print("RELATIONSHIP VALIDATOR TEST")
print("---------------------------")

print("Gene-Gene:", result1["validation_status"])
print("Drug-Target:", result2["validation_status"])
print("Gene-Disease:", result3["validation_status"])

assert result1["is_valid"] is True
assert result2["is_valid"] is True
assert result3["is_valid"] is False

print("\nAll tests passed!")
