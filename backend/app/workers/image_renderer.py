from app.celery_app import celery_app


@celery_app.task(name="app.workers.image_renderer.render_composite", bind=True)
def render_composite(self, render_job_id: str):
    """
    Render pipeline:
    1. Load parcel data + satellite imagery
    2. Place ADU sprite on buildable area
    3. Composite with shadow/blending
    4. Generate PDF
    5. Store outputs and update render_job status
    """
    # TODO: implement render pipeline
    # This will be built in todo #12 (2d-composite)
    pass
