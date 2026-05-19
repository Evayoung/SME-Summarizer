from sqlalchemy import Column, Integer, String, Numeric, DateTime, func
from app.infrastructure.database.session import Base

class SegmentAssignment(Base):
    __tablename__ = "segment_assignments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    customer_ref = Column(String(100), nullable=False, index=True)
    cluster_label = Column(Integer, nullable=False)
    archetype_name = Column(String(50), nullable=False)
    recency_value = Column(Numeric(10, 2))
    frequency_value = Column(Numeric(10, 2))
    monetary_value = Column(Numeric(12, 2))
    run_id = Column(String(36), nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())

class SegmentationRun(Base):
    __tablename__ = "segmentation_runs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    run_id = Column(String(36), unique=True, nullable=False, index=True)
    num_clusters = Column(Integer, nullable=False)
    silhouette_score = Column(Numeric(6, 4))
    davies_bouldin = Column(Numeric(6, 4))
    wcss = Column(Numeric(16, 4))
    total_customers = Column(Integer)
    filename = Column(String(255))
    metrics_json = Column(String, nullable=True)  # Store elbow and silhouette chart data
    pca_json = Column(String, nullable=True)      # Store PCA chart data
    created_at = Column(DateTime, server_default=func.now())
