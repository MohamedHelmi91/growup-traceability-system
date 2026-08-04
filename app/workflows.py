WORKFLOWS = {
    "farm_tracking": ["draft", "registered", "approved", "planted", "growing", "inspection", "harvest_ready", "harvested"],
    "post_harvest": ["received", "grading", "sorting", "processing", "packing", "quality_check", "approved", "cold_storage"],
    "cold_chain": ["planned", "pre_cooling", "stored", "loading", "in_transit", "delivered", "closed"],
    "export_programs": ["draft", "order_confirmed", "documents_pending", "documents_ready", "customs_submitted", "customs_cleared", "released"],
    "shipment_tracking": ["booked", "loaded", "departed", "in_transit", "arrived", "delivered", "closed"],
    "buyers": ["lead", "qualified", "onboarded", "order_active", "delivered", "feedback", "closed"],
    "financial_management": ["draft", "approved", "invoiced", "partially_paid", "paid", "settled", "closed"],
}


def validate_transition(module: str, current: str, target: str) -> bool:
    flow = WORKFLOWS.get(module, [])
    if not flow or target not in flow:
        return False
    if current not in flow:
        return target == flow[0]
    return flow.index(target) >= flow.index(current) - 1
