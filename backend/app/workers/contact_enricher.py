from app.celery_app import celery_app


@celery_app.task(name="app.workers.contact_enricher.enrich_contacts", bind=True)
def enrich_contacts(self, scan_id: str, min_score: float = 50.0):
    """
    Contact enrichment pipeline:
    1. Query eligible parcels above min_score threshold
    2. Batch owner name + mailing address to skip-tracing service
    3. Store returned phone + email in owners table
    """
    # TODO: implement contact enrichment
    # This will be built in todo #4 (skip-trace)
    pass
