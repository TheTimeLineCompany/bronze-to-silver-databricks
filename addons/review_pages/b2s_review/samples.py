"""A realistic supply-chain silver model (14 tables) and its conceptual model, for the preview and the tests.

Example content only: no client data.
"""
from __future__ import annotations


def _t(name, bo, cls, grain, pk, bk, cols, **kw):
    return {"name": name, "business_object": bo, "data_class": cls, "grain": grain, "primary_key": pk,
            "business_key": bk, "columns": [{"name": c, "type": t, **x} for c, t, *rest in cols
                                             for x in [rest[0] if rest else {}]], **kw}


def logical() -> dict:
    s, d, ts, i, n = "string", "date", "timestamp", "int", "decimal(18,4)"
    tables = [
        _t("slv_mst_supplier", "Supplier", "master", "One row per supplier code per validity period.",
           ["supplier_sk"], ["supplier_code"],
           [("supplier_sk", s), ("supplier_code", s), ("supplier_name", s), ("country_code", s),
            ("valid_from", ts), ("valid_to", ts)]),
        _t("slv_mst_part", "Part", "master", "One row per part number per validity period.", ["part_sk"],
           ["part_number"], [("part_sk", s), ("part_number", s), ("part_name", s), ("material_sk", s),
                             ("uom_code", s), ("valid_from", ts), ("valid_to", ts)]),
        _t("slv_mst_material", "Material", "reference", "One row per material code.", ["material_sk"],
           ["material_code"], [("material_sk", s), ("material_code", s), ("material_group", s)]),
        _t("slv_mst_buyer", "Buyer", "master", "One row per buyer per validity period.", ["buyer_sk"], ["buyer_id"],
           [("buyer_sk", s), ("buyer_id", s), ("department_code", s), ("valid_from", ts), ("valid_to", ts)]),
        _t("slv_mst_plant", "Plant", "master", "One row per plant code.", ["plant_sk"], ["plant_code"],
           [("plant_sk", s), ("plant_code", s), ("plant_name", s), ("country_code", s)]),
        _t("slv_ref_currency", "Currency", "reference", "One row per ISO currency code.", ["currency_sk"],
           ["currency_code"], [("currency_sk", s), ("currency_code", s)]),
        _t("slv_agr_contract", "Contract", "agreement", "One row per contract and validity start.", ["contract_sk"],
           ["contract_no", "valid_from"],
           [("contract_sk", s), ("contract_no", s), ("supplier_sk", s), ("buyer_sk", s), ("currency_sk", s),
            ("valid_from", d), ("valid_to", d)]),
        _t("slv_agr_contract_price", "Price", "agreement", "One row per contract, part and validity start.",
           ["contract_sk", "part_sk", "valid_from"], ["contract_no", "part_number", "valid_from"],
           [("contract_sk", s), ("part_sk", s), ("valid_from", d), ("contract_no", s), ("part_number", s),
            ("unit_price", n), ("price_unit", i), ("valid_to", d)]),
        _t("slv_evt_purchase_order", "PurchaseOrder", "event", "One row per purchase order.", ["po_sk"], ["po_number"],
           [("po_sk", s), ("po_number", s), ("supplier_sk", s), ("buyer_sk", s), ("plant_sk", s),
            ("contract_sk", s, {"status": "assumed", "assumption": "A-0007"}), ("ordered_at", ts)]),
        _t("slv_evt_po_line", "PurchaseOrder", "event", "One row per purchase order line.", ["po_sk", "line_no"],
           ["po_number", "line_no"],
           [("po_sk", s), ("line_no", i), ("po_number", s), ("part_sk", s), ("quantity", n), ("net_price", n),
            ("currency_sk", s), ("delivery_date", d)]),
        _t("slv_evt_shipment", "Shipment", "event", "One row per move plan.", ["shipment_sk"], ["plan_id"],
           [("shipment_sk", s), ("plan_id", s), ("po_sk", s), ("plan_status", s, {"status": "unknown",
                                                                                   "question": "Q-0004"})]),
        _t("slv_evt_shipment_leg", "ShipmentLeg", "event", "One row per leg of a move plan.",
           ["shipment_sk", "leg_no"], ["plan_id", "leg_no"],
           [("shipment_sk", s), ("leg_no", i), ("plan_id", s), ("container_sk", s), ("from_location_sk", s),
            ("to_location_sk", s), ("moved_at", ts, {"status": "assumed", "assumption": "A-0004"})]),
        _t("slv_mst_container", "Container", "master", "One row per container number per validity period.",
           ["container_sk"], ["container_no"], [("container_sk", s), ("container_no", s), ("iso_type", s)]),
        _t("slv_mst_location", "Location", "master", "One row per location code.", ["location_sk"], ["location_code"],
           [("location_sk", s), ("location_code", s), ("plant_sk", s), ("location_type", s)],
           status="assumed", assumption="A-0003"),
    ]

    def r(f, t, col, label=None, **kw):
        return {"from": f, "to": t, "fk_column": col, "cardinality": "N:1", **({"label": label} if label else {}), **kw}
    rels = [
        r("slv_mst_part", "slv_mst_material", "material_sk", "made of"),
        r("slv_agr_contract", "slv_mst_supplier", "supplier_sk", "with"),
        r("slv_agr_contract", "slv_mst_buyer", "buyer_sk", "owned by"),
        r("slv_agr_contract", "slv_ref_currency", "currency_sk", "priced in"),
        r("slv_agr_contract_price", "slv_agr_contract", "contract_sk", "part of"),
        r("slv_agr_contract_price", "slv_mst_part", "part_sk", "prices"),
        r("slv_evt_purchase_order", "slv_mst_supplier", "supplier_sk", "ordered from"),
        r("slv_evt_purchase_order", "slv_mst_buyer", "buyer_sk", "placed by"),
        r("slv_evt_purchase_order", "slv_mst_plant", "plant_sk", "delivered to"),
        r("slv_evt_purchase_order", "slv_agr_contract", "contract_sk", "under", status="assumed",
          assumption="A-0007"),
        r("slv_evt_po_line", "slv_evt_purchase_order", "po_sk", "line of"),
        r("slv_evt_po_line", "slv_mst_part", "part_sk", "orders"),
        r("slv_evt_po_line", "slv_ref_currency", "currency_sk", "in"),
        r("slv_evt_shipment", "slv_evt_purchase_order", "po_sk", "ships"),
        r("slv_evt_shipment_leg", "slv_evt_shipment", "shipment_sk", "part of"),
        r("slv_evt_shipment_leg", "slv_mst_container", "container_sk", "moves"),
        r("slv_evt_shipment_leg", "slv_mst_location", "from_location_sk", "departs from"),
        r("slv_evt_shipment_leg", "slv_mst_location", "to_location_sk", "arrives at"),
        r("slv_mst_location", "slv_mst_plant", "plant_sk", "inside", status="unknown", question="Q-0006"),
    ]
    return {"tables": tables, "relationships": rels}


def conceptual() -> dict:
    objs = ["Supplier", "Part", "Material", "Buyer", "Plant", "Contract", "Price", "PurchaseOrder", "Shipment",
            "ShipmentLeg", "Container", "Location"]
    objects = [{"name": o, "status": "known", "tables": []} for o in objs]
    objects[-1].update(status="assumed", assumption="A-0003")
    rel = [("Part", "Material", "made_of"), ("Contract", "Supplier", "with"), ("Contract", "Buyer", "owned_by"),
           ("Price", "Contract", "part_of"), ("Price", "Part", "prices"), ("PurchaseOrder", "Supplier", "ordered_from"),
           ("PurchaseOrder", "Buyer", "placed_by"), ("PurchaseOrder", "Plant", "delivered_to"),
           ("Shipment", "PurchaseOrder", "ships"), ("ShipmentLeg", "Shipment", "part_of"),
           ("ShipmentLeg", "Container", "moves"), ("ShipmentLeg", "Location", "departs_from"),
           ("Location", "Plant", "inside")]
    rels = [{"from": a, "to": b, "verb": v, "cardinality": "N:1", "status": "known"} for a, b, v in rel]
    rels[-1].update(status="unknown", question="Q-0006")
    return {"objects": objects, "relationships": rels}
