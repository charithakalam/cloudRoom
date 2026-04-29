from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# association table for users <-> teams (many-to-many)
team_members = db.Table(
    'team_members',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id')),
    db.Column('team_id', db.Integer, db.ForeignKey('team.id'))
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # basic account/profile
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    # contact & IDs
    mobile = db.Column(db.String(20))
    roll_number = db.Column(db.String(100))
    codechef = db.Column(db.String(100))
    hackerrank = db.Column(db.String(100))
    leetcode = db.Column(db.String(100))

    # profile fields
    bio = db.Column(db.Text)
    skills = db.Column(db.String(500))
    college = db.Column(db.String(200))
    branch = db.Column(db.String(200))
    year = db.Column(db.String(50))

    # uploads (store filenames)
    resume_filename = db.Column(db.String(300))
    certificates_filename = db.Column(db.String(300))

    # relationships & metadata
    projects = db.relationship('Project', backref='owner', lazy=True)
    teams = db.relationship('Team', secondary=team_members, back_populates='members')

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        """Hashes and stores a password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verifies a password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    github = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    def __repr__(self):
        return f'<Project {self.title}>'

class Event(db.Model):
    __tablename__ = 'events'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    date = db.Column(db.DateTime)
    location = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Event {self.title}>'

class Registration(db.Model):
    __tablename__ = 'registrations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('registrations', lazy='dynamic'))
    event = db.relationship('Event', backref=db.backref('registrations', lazy='dynamic'))

    def __repr__(self):
        return f'<Registration user={self.user_id} event={self.event_id}>'

class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)

    # ✅ TEAM LEADER
    leader_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    leader = db.relationship('User', backref='leading_teams')

    # ✅ TEAM SIZE LIMIT
    size_limit = db.Column(db.Integer, default=4)

    # Members
    members = db.relationship('User', secondary=team_members, back_populates='teams')

    def __repr__(self):
        return f'<Team {self.name}>'


# ✅ JOIN REQUEST SYSTEM
class TeamJoinRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey('team.id'))
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))   # person requesting
    status = db.Column(db.String(20), default="pending")

    team = db.relationship('Team', backref='join_requests')
    sender = db.relationship('User')


class Club(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(250), nullable=False, unique=True)
    description = db.Column(db.Text)
    contact = db.Column(db.String(200))      # phone or email
    faculty_incharge = db.Column(db.String(200))
    website = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Club {self.name}>'

class StudentChapter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(250), nullable=False, unique=True)
    associated_club = db.Column(db.String(250))  # optional string reference
    description = db.Column(db.Text)
    contact = db.Column(db.String(200))
    student_lead = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<StudentChapter {self.name}>'

class TeamInvite(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    team_id = db.Column(db.Integer, db.ForeignKey('team.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    team = db.relationship('Team', foreign_keys=[team_id])
    user = db.relationship('User', foreign_keys=[user_id])
    sender = db.relationship('User', foreign_keys=[sender_id])

    def __repr__(self):
        return f'<Invite team={self.team_id} user={self.user_id}>'
