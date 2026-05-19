SEGMENT_SEQUENCE = [
    "Champions",
    "Loyal Customers",
    "Promising",
    "At-Risk",
    "Lost / Hibernating",
]

SEGMENT_COLORS = {
    "Champions": "#198754",
    "Loyal Customers": "#6c757d",
    "Promising": "#0dcaf0",
    "At-Risk": "#ffc107",
    "Lost / Hibernating": "#dc3545",
}

SEGMENT_ACTIONS = {
    "Champions": "Reward with loyalty perks. Ask for referrals and product reviews.",
    "Loyal Customers": "Offer upsell and cross-sell promotions. Enroll in loyalty programme.",
    "Promising": "Send a welcome series. Offer a first-repeat-purchase discount.",
    "At-Risk": "Launch an immediate win-back campaign with a time-limited offer.",
    "Lost / Hibernating": "Send a re-engagement email. Consider removing from active list.",
}

SEGMENT_DESCRIPTIONS = {
    "Champions": "This customer purchases very recently, frequently, and with high value.",
    "Loyal Customers": "This customer purchases regularly and contributes steadily to revenue.",
    "Promising": "Recent buyer with growing frequency and encouraging spend potential.",
    "At-Risk": "This customer once showed value but has become inactive recently.",
    "Lost / Hibernating": "This customer has been inactive for a long time and is likely churned.",
}

SEGMENT_ORDER = {name: index for index, name in enumerate(SEGMENT_SEQUENCE)}


def segment_color(name: str) -> str:
    return SEGMENT_COLORS.get(name, "#0d6efd")


def segment_action(name: str) -> str:
    return SEGMENT_ACTIONS.get(name, "Identify specific needs and send targeted promotions.")


def segment_description(name: str) -> str:
    return SEGMENT_DESCRIPTIONS.get(name, "Review customer history for additional context.")


def ordered_segment_names(names):
    return sorted(names, key=lambda value: SEGMENT_ORDER.get(value, len(SEGMENT_ORDER)))
