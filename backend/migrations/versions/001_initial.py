"""Initial schema - all tables

Revision ID: 001_initial
Revises: 
Create Date: 2025-01-01 00:00:00.000000

"""
from typing import Sequence, Union
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # vessels
    op.create_table('vessels',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('imo_number', sa.String(10), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('flag', sa.String(3), nullable=True),
        sa.Column('loa_meters', sa.Float(), nullable=False),
        sa.Column('beam_meters', sa.Float(), nullable=False),
        sa.Column('draft_meters', sa.Float(), nullable=False),
        sa.Column('cargo_type', sa.Enum('container','bulk_dry','bulk_liquid','ro_ro','general', name='cargotype'), nullable=False),
        sa.Column('teu_capacity', sa.Integer(), nullable=True),
        sa.Column('gross_tonnage', sa.Float(), nullable=True),
        sa.Column('eta', sa.DateTime(timezone=True), nullable=False),
        sa.Column('etd', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.Enum('expected','anchored','berthed','departed','cancelled', name='vesselstatus'), nullable=False, server_default='expected'),
        sa.Column('agent_name', sa.String(120), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_vessels'),
        sa.UniqueConstraint('imo_number', name='uq_vessels_imo_number'),
    )

    # berths
    op.create_table('berths',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('code', sa.String(20), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('length_meters', sa.Float(), nullable=False),
        sa.Column('depth_meters', sa.Float(), nullable=False),
        sa.Column('max_vessel_loa', sa.Float(), nullable=False),
        sa.Column('max_vessel_draft', sa.Float(), nullable=False),
        sa.Column('supported_cargo', sa.JSON(), nullable=False),
        sa.Column('max_cranes', sa.Integer(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_berths'),
        sa.UniqueConstraint('code', name='uq_berths_code'),
    )

    # schedule_runs
    op.create_table('schedule_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('triggered_by', sa.String(80), nullable=False),
        sa.Column('solver_status', sa.Enum('pending','running','optimal','feasible','infeasible','timeout','error', name='solverstatus'), nullable=False),
        sa.Column('horizon_hours', sa.Integer(), nullable=False),
        sa.Column('solve_time_seconds', sa.Float(), nullable=True),
        sa.Column('objective_value', sa.Float(), nullable=True),
        sa.Column('explanation', sa.JSON(), nullable=True),
        sa.Column('solver_metadata', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_schedule_runs'),
    )

    # berth_allocations
    op.create_table('berth_allocations',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('vessel_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('berth_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('start_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.Enum('proposed','confirmed','active','completed','cancelled', name='allocationstatus'), nullable=False, server_default='proposed'),
        sa.Column('solver_score', sa.Float(), nullable=True),
        sa.Column('schedule_run_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['vessel_id'], ['vessels.id'], name='fk_berth_allocations_vessel_id_vessels', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['berth_id'], ['berths.id'], name='fk_berth_allocations_berth_id_berths', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['schedule_run_id'], ['schedule_runs.id'], name='fk_berth_allocations_schedule_run_id_schedule_runs', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name='pk_berth_allocations'),
        sa.UniqueConstraint('berth_id', 'start_time', name='uq_berth_start'),
    )

    # cranes
    op.create_table('cranes',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('code', sa.String(20), nullable=False),
        sa.Column('name', sa.String(80), nullable=False),
        sa.Column('crane_type', sa.Enum('sts','rtg','reach_stacker','mobile', name='cranetype'), nullable=False),
        sa.Column('home_berth_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('reachable_berths', sa.JSON(), nullable=True),
        sa.Column('moves_per_hour', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum('available','assigned','maintenance','breakdown', name='cranestatus'), nullable=False, server_default='available'),
        sa.Column('last_maintenance', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['home_berth_id'], ['berths.id'], name='fk_cranes_home_berth_id_berths', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name='pk_cranes'),
        sa.UniqueConstraint('code', name='uq_cranes_code'),
    )

    # crane_assignments
    op.create_table('crane_assignments',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('crane_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('allocation_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('start_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('moves_assigned', sa.Integer(), nullable=False),
        sa.Column('moves_completed', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['crane_id'], ['cranes.id'], name='fk_crane_assignments_crane_id_cranes', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['allocation_id'], ['berth_allocations.id'], name='fk_crane_assignments_allocation_id_berth_allocations', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name='pk_crane_assignments'),
    )

    # trucks
    op.create_table('trucks',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('license_plate', sa.String(20), nullable=False),
        sa.Column('carrier_name', sa.String(120), nullable=False),
        sa.Column('driver_name', sa.String(120), nullable=True),
        sa.Column('weight_capacity_kg', sa.Integer(), nullable=False),
        sa.Column('status', sa.Enum('available','queued','at_gate','in_yard','departed', name='truckstatus'), nullable=False, server_default='available'),
        sa.Column('rfid_tag', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id', name='pk_trucks'),
        sa.UniqueConstraint('license_plate', name='uq_trucks_license_plate'),
        sa.UniqueConstraint('rfid_tag', name='uq_trucks_rfid_tag'),
    )

    # truck_trips
    op.create_table('truck_trips',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('truck_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('allocation_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('scheduled_gate_in', sa.DateTime(timezone=True), nullable=True),
        sa.Column('actual_gate_in', sa.DateTime(timezone=True), nullable=True),
        sa.Column('actual_gate_out', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.Enum('scheduled','gate_in','in_progress','gate_out','completed','cancelled', name='tripstatus'), nullable=False, server_default='scheduled'),
        sa.Column('container_ids', sa.JSON(), nullable=True),
        sa.Column('priority', sa.Integer(), nullable=False),
        sa.Column('actual_wait_minutes', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['truck_id'], ['trucks.id'], name='fk_truck_trips_truck_id_trucks', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['allocation_id'], ['berth_allocations.id'], name='fk_truck_trips_allocation_id_berth_allocations', ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name='pk_truck_trips'),
    )

    # Indexes for performance
    op.create_index('ix_vessels_eta', 'vessels', ['eta'])
    op.create_index('ix_vessels_status', 'vessels', ['status'])
    op.create_index('ix_berth_allocations_berth_id', 'berth_allocations', ['berth_id'])
    op.create_index('ix_berth_allocations_vessel_id', 'berth_allocations', ['vessel_id'])
    op.create_index('ix_berth_allocations_start_time', 'berth_allocations', ['start_time'])
    op.create_index('ix_truck_trips_truck_id', 'truck_trips', ['truck_id'])
    op.create_index('ix_truck_trips_status', 'truck_trips', ['status'])


def downgrade() -> None:
    op.drop_table('truck_trips')
    op.drop_table('trucks')
    op.drop_table('crane_assignments')
    op.drop_table('cranes')
    op.drop_table('berth_allocations')
    op.drop_table('schedule_runs')
    op.drop_table('berths')
    op.drop_table('vessels')
    # Drop enums
    for enum in ['cargotype','vesselstatus','allocationstatus','cranetype','cranestatus','truckstatus','tripstatus','solverstatus']:
        sa.Enum(name=enum).drop(op.get_bind(), checkfirst=True)
