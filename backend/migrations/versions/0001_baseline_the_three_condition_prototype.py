"""Baseline: the three-condition prototype"""
import sqlalchemy as sa
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('participants',
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('seq', sa.Integer(), nullable=False),
    sa.Column('condition', sa.String(length=16), nullable=True),
    sa.Column('stratum', sa.String(length=8), nullable=True),
    sa.Column('form_order', sa.String(length=3), nullable=False),
    sa.Column('year_of_study', sa.Integer(), nullable=True),
    sa.Column('prior_experience', sa.String(length=64), nullable=True),
    sa.Column('learning_preference', sa.String(length=64), nullable=True),
    sa.Column('webcam_consent', sa.Boolean(), nullable=False),
    sa.Column('consented_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('session1_completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('lesson_completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('participant_id')
    )
    op.create_index(op.f('ix_participants_seq'), 'participants', ['seq'], unique=True)
    op.create_table('policy_versions',
    sa.Column('version_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('weights', sa.JSON(), nullable=False),
    sa.Column('lower_threshold', sa.Float(), nullable=False),
    sa.Column('upper_threshold', sa.Float(), nullable=False),
    sa.Column('frozen', sa.Boolean(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('version_id')
    )
    op.create_table('problems',
    sa.Column('problem_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('key', sa.String(length=32), nullable=False),
    sa.Column('kind', sa.String(length=8), nullable=False),
    sa.Column('form', sa.String(length=1), nullable=True),
    sa.Column('item_no', sa.Integer(), nullable=True),
    sa.Column('item_type', sa.String(length=8), nullable=True),
    sa.Column('topic', sa.String(length=64), nullable=False),
    sa.Column('title', sa.String(length=128), nullable=True),
    sa.Column('prompt', sa.Text(), nullable=False),
    sa.Column('answer_key', sa.JSON(), nullable=False),
    sa.Column('reference_solution', sa.String(length=256), nullable=True),
    sa.Column('hints', sa.JSON(), nullable=False),
    sa.Column('difficulty', sa.Integer(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('problem_id'),
    sa.UniqueConstraint('key')
    )
    op.create_table('users',
    sa.Column('user_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('email', sa.String(length=128), nullable=False),
    sa.Column('password_hash', sa.String(length=128), nullable=False),
    sa.Column('role', sa.String(length=16), nullable=False),
    sa.PrimaryKeyConstraint('user_id'),
    sa.UniqueConstraint('email')
    )
    op.create_table('sessions',
    sa.Column('session_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('condition', sa.String(length=16), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('webcam_enabled', sa.Boolean(), nullable=False),
    sa.Column('current_problem_id', sa.Integer(), nullable=True),
    sa.Column('problems_solved', sa.Integer(), nullable=False),
    sa.Column('policy_level', sa.String(length=16), nullable=False),
    sa.Column('policy_pending', sa.String(length=16), nullable=True),
    sa.ForeignKeyConstraint(['current_problem_id'], ['problems.problem_id'], ),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.participant_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('session_id')
    )
    op.create_index(op.f('ix_sessions_participant_id'), 'sessions', ['participant_id'], unique=False)
    op.create_table('survey_responses',
    sa.Column('response_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('instrument', sa.String(length=16), nullable=False),
    sa.Column('item_no', sa.Integer(), nullable=False),
    sa.Column('value', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.participant_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('response_id')
    )
    op.create_index(op.f('ix_survey_responses_participant_id'), 'survey_responses', ['participant_id'], unique=False)
    op.create_table('test_attempts',
    sa.Column('attempt_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('participant_id', sa.String(length=16), nullable=False),
    sa.Column('test_type', sa.String(length=8), nullable=False),
    sa.Column('form', sa.String(length=1), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('max_score', sa.Float(), nullable=False),
    sa.Column('answers', sa.JSON(), nullable=False),
    sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['participant_id'], ['participants.participant_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('attempt_id'),
    sa.UniqueConstraint('participant_id', 'test_type')
    )
    op.create_index(op.f('ix_test_attempts_participant_id'), 'test_attempts', ['participant_id'], unique=False)
    op.create_table('turns',
    sa.Column('turn_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('problem_id', sa.Integer(), nullable=True),
    sa.Column('turn_no', sa.Integer(), nullable=False),
    sa.Column('role', sa.String(length=8), nullable=False),
    sa.Column('kind', sa.String(length=12), nullable=False),
    sa.Column('message', sa.Text(), nullable=True),
    sa.Column('pattern', sa.String(length=256), nullable=True),
    sa.Column('is_correct', sa.Boolean(), nullable=True),
    sa.Column('correctness_level', sa.Integer(), nullable=True),
    sa.Column('reasoning_level', sa.Integer(), nullable=True),
    sa.Column('response_time_ms', sa.Integer(), nullable=True),
    sa.Column('client_shown_at', sa.BigInteger(), nullable=True),
    sa.Column('client_submitted_at', sa.BigInteger(), nullable=True),
    sa.Column('flagged', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['problem_id'], ['problems.problem_id'], ),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.session_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('turn_id')
    )
    op.create_index(op.f('ix_turns_session_id'), 'turns', ['session_id'], unique=False)
    op.create_table('webcam_windows',
    sa.Column('window_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('window_start', sa.BigInteger(), nullable=False),
    sa.Column('window_end', sa.BigInteger(), nullable=False),
    sa.Column('confusion_prob', sa.Float(), nullable=True),
    sa.Column('disengaged_prob', sa.Float(), nullable=True),
    sa.Column('face_ratio', sa.Float(), nullable=True),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.session_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('window_id')
    )
    op.create_index(op.f('ix_webcam_windows_session_id'), 'webcam_windows', ['session_id'], unique=False)
    op.create_table('decisions',
    sa.Column('decision_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('turn_id', sa.Integer(), nullable=False),
    sa.Column('reply_turn_id', sa.Integer(), nullable=True),
    sa.Column('policy_version_id', sa.Integer(), nullable=True),
    sa.Column('suggested_level', sa.String(length=16), nullable=True),
    sa.Column('support_level', sa.String(length=16), nullable=False),
    sa.Column('mode', sa.String(length=8), nullable=False),
    sa.Column('action', sa.String(length=32), nullable=False),
    sa.Column('reason', sa.String(length=16), nullable=True),
    sa.Column('llm_model', sa.String(length=64), nullable=True),
    sa.Column('temperature', sa.Float(), nullable=True),
    sa.Column('tokens_in', sa.Integer(), nullable=True),
    sa.Column('tokens_out', sa.Integer(), nullable=True),
    sa.Column('latency_ms', sa.Integer(), nullable=True),
    sa.Column('generation_status', sa.String(length=16), nullable=True),
    sa.Column('generation_issues', sa.Text(), nullable=True),
    sa.Column('in_review_sample', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['policy_version_id'], ['policy_versions.version_id'], ),
    sa.ForeignKeyConstraint(['reply_turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('decision_id')
    )
    op.create_index(op.f('ix_decisions_turn_id'), 'decisions', ['turn_id'], unique=False)
    op.create_table('signals',
    sa.Column('turn_id', sa.Integer(), nullable=False),
    sa.Column('errors_norm', sa.Float(), nullable=True),
    sa.Column('hints_norm', sa.Float(), nullable=True),
    sa.Column('rt_norm', sa.Float(), nullable=True),
    sa.Column('quality', sa.Integer(), nullable=True),
    sa.Column('quality_source', sa.String(length=12), nullable=True),
    sa.Column('self_report', sa.String(length=8), nullable=True),
    sa.Column('webcam_conf', sa.Float(), nullable=True),
    sa.Column('struggle_score', sa.Float(), nullable=True),
    sa.Column('support_level', sa.String(length=16), nullable=True),
    sa.Column('consecutive_errors', sa.Integer(), nullable=False),
    sa.Column('behaviour', sa.String(length=24), nullable=True),
    sa.Column('new_problem', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['turn_id'], ['turns.turn_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('turn_id')
    )
    op.create_table('decision_ratings',
    sa.Column('rating_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('decision_id', sa.Integer(), nullable=False),
    sa.Column('rater_id', sa.Integer(), nullable=False),
    sa.Column('rating', sa.String(length=24), nullable=False),
    sa.Column('criteria', sa.JSON(), nullable=True),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['decision_id'], ['decisions.decision_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['rater_id'], ['users.user_id'], ),
    sa.PrimaryKeyConstraint('rating_id'),
    sa.UniqueConstraint('decision_id', 'rater_id')
    )
    op.create_index(op.f('ix_decision_ratings_decision_id'), 'decision_ratings', ['decision_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_decision_ratings_decision_id'), table_name='decision_ratings')
    op.drop_table('decision_ratings')
    op.drop_table('signals')
    op.drop_index(op.f('ix_decisions_turn_id'), table_name='decisions')
    op.drop_table('decisions')
    op.drop_index(op.f('ix_webcam_windows_session_id'), table_name='webcam_windows')
    op.drop_table('webcam_windows')
    op.drop_index(op.f('ix_turns_session_id'), table_name='turns')
    op.drop_table('turns')
    op.drop_index(op.f('ix_test_attempts_participant_id'), table_name='test_attempts')
    op.drop_table('test_attempts')
    op.drop_index(op.f('ix_survey_responses_participant_id'), table_name='survey_responses')
    op.drop_table('survey_responses')
    op.drop_index(op.f('ix_sessions_participant_id'), table_name='sessions')
    op.drop_table('sessions')
    op.drop_table('users')
    op.drop_table('problems')
    op.drop_table('policy_versions')
    op.drop_index(op.f('ix_participants_seq'), table_name='participants')
    op.drop_table('participants')
