"""Klass: skills, diagnosis, learner model, studies"""
import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('skills',
    sa.Column('skill_id', sa.String(length=16), nullable=False),
    sa.Column('course', sa.String(length=16), nullable=False),
    sa.Column('letter', sa.String(length=1), nullable=False),
    sa.Column('name', sa.String(length=64), nullable=False),
    sa.Column('summary', sa.String(length=128), nullable=False),
    sa.Column('lesson', sa.JSON(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('skill_id')
    )
    op.create_table('lesson_progress',
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('skill_id', sa.String(length=16), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.participant_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.skill_id'], ),
    sa.PrimaryKeyConstraint('participant_id', 'skill_id')
    )
    op.create_table('misconceptions',
    sa.Column('misconception_id', sa.String(length=32), nullable=False),
    sa.Column('skill_id', sa.String(length=16), nullable=False),
    sa.Column('name', sa.String(length=64), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('example', sa.String(length=128), nullable=False),
    sa.Column('example_task', sa.String(length=128), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.skill_id'], ),
    sa.PrimaryKeyConstraint('misconception_id')
    )
    op.create_table('problem_revisions',
    sa.Column('revision_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('problem_id', sa.Integer(), nullable=False),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('content', sa.JSON(), nullable=False),
    sa.Column('changed_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['problem_id'], ['problems.problem_id'], ),
    sa.PrimaryKeyConstraint('revision_id')
    )
    op.create_index(op.f('ix_problem_revisions_problem_id'), 'problem_revisions', ['problem_id'], unique=False)
    op.create_table('skill_state',
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('skill_id', sa.String(length=16), nullable=False),
    sa.Column('p_known', sa.Float(), nullable=False),
    sa.Column('answers_seen', sa.Integer(), nullable=False),
    sa.Column('updated_turn_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.participant_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.skill_id'], ),
    sa.PrimaryKeyConstraint('participant_id', 'skill_id')
    )
    op.create_table('misconception_state',
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('misconception_id', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('times_seen', sa.Integer(), nullable=False),
    sa.Column('last_help', sa.String(length=32), nullable=True),
    sa.Column('recurrences', sa.Integer(), nullable=False),
    sa.Column('updated_turn_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['misconception_id'], ['misconceptions.misconception_id'], ),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.participant_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('participant_id', 'misconception_id')
    )
    op.create_table('diagnoses',
    sa.Column('diagnosis_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('turn_id', sa.Integer(), nullable=False),
    sa.Column('misconception_id', sa.String(length=32), nullable=True),
    sa.Column('is_unknown', sa.Boolean(), nullable=False),
    sa.Column('repair', sa.String(length=256), nullable=True),
    sa.Column('focus', sa.JSON(), nullable=True),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('edits_tried', sa.Integer(), nullable=False),
    sa.Column('reason', sa.String(length=24), nullable=True),
    sa.Column('working', sa.JSON(), nullable=True),
    sa.Column('time_ms', sa.Integer(), nullable=False),
    sa.Column('engine_version', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['misconception_id'], ['misconceptions.misconception_id'], ),
    sa.ForeignKeyConstraint(['turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('diagnosis_id'),
    sa.UniqueConstraint('turn_id')
    )
    op.create_table('diagnosis_items',
    sa.Column('item_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('turn_id', sa.Integer(), nullable=False),
    sa.Column('agreed', sa.String(length=32), nullable=True),
    sa.Column('llm_label', sa.String(length=32), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('item_id'),
    sa.UniqueConstraint('turn_id')
    )
    op.create_table('learner_events',
    sa.Column('event_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('turn_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=12), nullable=False),
    sa.Column('skill_id', sa.String(length=16), nullable=True),
    sa.Column('p_before', sa.Float(), nullable=True),
    sa.Column('p_after', sa.Float(), nullable=True),
    sa.Column('misconception_id', sa.String(length=32), nullable=True),
    sa.Column('status_before', sa.String(length=12), nullable=True),
    sa.Column('status_after', sa.String(length=12), nullable=True),
    sa.ForeignKeyConstraint(['turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('event_id')
    )
    op.create_index(op.f('ix_learner_events_turn_id'), 'learner_events', ['turn_id'], unique=False)
    op.create_table('policy_replies',
    sa.Column('reply_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('turn_id', sa.Integer(), nullable=False),
    sa.Column('condition', sa.String(length=16), nullable=False),
    sa.Column('policy_version_id', sa.Integer(), nullable=True),
    sa.Column('level', sa.String(length=16), nullable=False),
    sa.Column('action', sa.String(length=32), nullable=False),
    sa.Column('target', sa.String(length=32), nullable=True),
    sa.Column('message', sa.Text(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('reply_id'),
    sa.UniqueConstraint('turn_id', 'condition')
    )
    op.create_index(op.f('ix_policy_replies_turn_id'), 'policy_replies', ['turn_id'], unique=False)
    op.create_table('diagnosis_labels',
    sa.Column('label_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('item_id', sa.Integer(), nullable=False),
    sa.Column('rater_id', sa.Integer(), nullable=False),
    sa.Column('label', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['item_id'], ['diagnosis_items.item_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['rater_id'], ['users.user_id'], ),
    sa.PrimaryKeyConstraint('label_id'),
    sa.UniqueConstraint('item_id', 'rater_id')
    )
    op.create_table('policy_reply_ratings',
    sa.Column('rating_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('reply_id', sa.Integer(), nullable=False),
    sa.Column('rater_id', sa.Integer(), nullable=False),
    sa.Column('rating', sa.String(length=24), nullable=False),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['rater_id'], ['users.user_id'], ),
    sa.ForeignKeyConstraint(['reply_id'], ['policy_replies.reply_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('rating_id'),
    sa.UniqueConstraint('reply_id', 'rater_id')
    )
    op.add_column('decisions', sa.Column('target', sa.String(length=32), nullable=True))
    op.add_column('decisions', sa.Column('target_status', sa.String(length=12), nullable=True))
    op.add_column('decisions', sa.Column('basis', sa.String(length=128), nullable=True))
    op.add_column('decisions', sa.Column('annotation', sa.JSON(), nullable=True))
    op.add_column('decisions', sa.Column('drafts', sa.JSON(), nullable=True))
    op.add_column('participants', sa.Column('design', sa.String(length=16), server_default='three_condition', nullable=False))
    op.add_column('participants', sa.Column('mode', sa.String(length=8), server_default='study', nullable=False))
    op.add_column('participants', sa.Column('allocation_block', sa.Integer(), nullable=True))
    op.add_column('participants', sa.Column('skill_allocation', sa.String(length=4), nullable=True))
    op.create_index('uq_allocation', 'participants', ['allocation_block', 'skill_allocation'], unique=True)
    op.add_column('policy_versions', sa.Column('design', sa.String(length=16), server_default='three_condition', nullable=False))
    op.add_column('policy_versions', sa.Column('uses_diagnosis', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column('policy_versions', sa.Column('bkt', sa.JSON(), nullable=True))
    op.add_column('problems', sa.Column('skill_id', sa.String(length=16), nullable=True))
    op.add_column('problems', sa.Column('check_for_id', sa.Integer(), nullable=True))
    op.add_column('problems', sa.Column('examples', sa.JSON(), nullable=True))
    op.add_column('problems', sa.Column('expected', sa.JSON(), nullable=True))
    op.add_column('problems', sa.Column('revision', sa.Integer(), server_default='1', nullable=False))
    op.add_column('sessions', sa.Column('skill_id', sa.String(length=16), nullable=True))
    op.add_column('sessions', sa.Column('policy_version_id', sa.Integer(), nullable=True))
    op.add_column('sessions', sa.Column('phase', sa.String(length=8), server_default='practice', nullable=False))
    op.add_column('turns', sa.Column('help_used', sa.Boolean(), nullable=True))
    op.add_column('turns', sa.Column('problem_revision', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('turns', 'problem_revision')
    op.drop_column('turns', 'help_used')
    op.drop_column('sessions', 'phase')
    op.drop_column('sessions', 'policy_version_id')
    op.drop_column('sessions', 'skill_id')
    op.drop_column('problems', 'revision')
    op.drop_column('problems', 'expected')
    op.drop_column('problems', 'examples')
    op.drop_column('problems', 'check_for_id')
    op.drop_column('problems', 'skill_id')
    op.drop_column('policy_versions', 'bkt')
    op.drop_column('policy_versions', 'uses_diagnosis')
    op.drop_column('policy_versions', 'design')
    op.drop_index('uq_allocation', table_name='participants')
    op.drop_column('participants', 'skill_allocation')
    op.drop_column('participants', 'allocation_block')
    op.drop_column('participants', 'mode')
    op.drop_column('participants', 'design')
    op.drop_column('decisions', 'drafts')
    op.drop_column('decisions', 'annotation')
    op.drop_column('decisions', 'basis')
    op.drop_column('decisions', 'target_status')
    op.drop_column('decisions', 'target')
    op.drop_table('policy_reply_ratings')
    op.drop_table('diagnosis_labels')
    op.drop_index(op.f('ix_policy_replies_turn_id'), table_name='policy_replies')
    op.drop_table('policy_replies')
    op.drop_index(op.f('ix_learner_events_turn_id'), table_name='learner_events')
    op.drop_table('learner_events')
    op.drop_table('diagnosis_items')
    op.drop_table('diagnoses')
    op.drop_table('misconception_state')
    op.drop_table('skill_state')
    op.drop_index(op.f('ix_problem_revisions_problem_id'), table_name='problem_revisions')
    op.drop_table('problem_revisions')
    op.drop_table('misconceptions')
    op.drop_table('lesson_progress')
    op.drop_table('skills')
