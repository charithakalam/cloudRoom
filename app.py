import os
import re
import io
import csv
from datetime import datetime

from flask import (
    Flask, render_template, redirect, url_for, request, flash,
    send_from_directory, make_response, current_app, abort
)
from sqlalchemy import text
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)

from config import Config
from models import (
    db, User, Project, Event, Team, Club, StudentChapter, Registration,
    TeamJoinRequest, TeamInvite, TeamJoinRequest       # <- make sure these exist in models.py
)

# -------------------------
# Validation regexes
# -------------------------
EMAIL_RE = re.compile(r"^[^@]+@[^@]+\.[^@]+$")
PASSWORD_RE = re.compile(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[\W_]).{8,}$')
MOBILE_RE = re.compile(r'^\d{10}$')


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # sensible defaults
    if not app.config.get("ALLOWED_EXTENSIONS"):
        app.config["ALLOWED_EXTENSIONS"] = {"pdf", "png", "jpg", "jpeg"}
    if not app.config.get("UPLOAD_FOLDER"):
        app.config["UPLOAD_FOLDER"] = os.path.join(app.instance_path, "uploads")
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'login'

    with app.app_context():
        db.create_all()

    # -------------------------
    # Helpers
    # -------------------------
    def allowed_file(filename):
        return bool(filename) and '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # -------------------------
    # Core pages
    # -------------------------
    @app.route('/')
    def index():
        projects = Project.query.order_by(Project.created_at.desc()).limit(6).all()
        events = Event.query.order_by(Event.date).limit(5).all()
        return render_template('index.html', projects=projects, events=events)

    @app.route('/projects')
    def projects():
        all_projects = Project.query.order_by(Project.created_at.desc()).all()
        return render_template('projects.html', projects=all_projects)

    @app.route('/users')
    @login_required
    def users():
        # your existing logic
        return render_template('users.html')

    @app.route('/project/<int:project_id>')
    def view_project(project_id):
        p = Project.query.get_or_404(project_id)
        return render_template('project_detail.html', p=p)

    # -------------------------
    # Profile
    # -------------------------
    @app.route('/profile')
    @app.route('/profile/<int:user_id>')
    def profile(user_id=None):
        if user_id is None:
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            user = current_user
        else:
            user = User.query.get_or_404(user_id)
        return render_template('profile.html', user=user)

    @app.route('/user/<int:user_id>')
    def view_user(user_id):
        user = User.query.get_or_404(user_id)
        return render_template('view_user.html', user=user)

    @app.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
    def edit_user(user_id):
        user = User.query.get_or_404(user_id)
        if request.method == 'POST':
            user.name = request.form.get('name')
            user.email = request.form.get('email')
            user.mobile = request.form.get('mobile')
            user.roll_number = request.form.get('roll_number')
            user.college = request.form.get('college')
            user.branch = request.form.get('branch')
            user.year = request.form.get('year')
            user.skills = request.form.get('skills')
            user.codechef = request.form.get('codechef')
            user.hackerrank = request.form.get('hackerrank')
            user.leetcode = request.form.get('leetcode')
            db.session.commit()
            flash('User details updated successfully!', 'success')
            return redirect(url_for('view_user', user_id=user.id))
        return render_template('edit_user.html', user=user)

    @app.route('/profile_setup', methods=['GET', 'POST'])
    @login_required
    def profile_setup():
        user = current_user
        upload_folder = current_app.config.get('UPLOAD_FOLDER')
        if upload_folder:
            os.makedirs(upload_folder, exist_ok=True)

        if request.method == 'POST':
            college = request.form.get('college', '').strip()
            branch = request.form.get('branch', '').strip()
            year = request.form.get('year', '').strip()
            skills = request.form.get('skills', '').strip()

            if not all([college, branch, year, skills]):
                flash('Please fill all profile fields.', 'danger')
                return redirect(url_for('profile_setup'))

            resume = request.files.get('resume')
            certs = request.files.get('certificates')

            if resume and resume.filename:
                if not allowed_file(resume.filename):
                    flash('Resume must be a PDF or image.', 'danger')
                    return redirect(url_for('profile_setup'))
                resume_fn = secure_filename(f"{user.id}_resume_{resume.filename}")
                resume.save(os.path.join(upload_folder, resume_fn))
                user.resume_filename = resume_fn

            if certs and certs.filename:
                if not allowed_file(certs.filename):
                    flash('Certificates must be pdf/images.', 'danger')
                    return redirect(url_for('profile_setup'))
                certs_fn = secure_filename(f"{user.id}_certs_{certs.filename}")
                certs.save(os.path.join(upload_folder, certs_fn))
                user.certificates_filename = certs_fn

            user.college = college
            user.branch = branch
            user.year = year
            user.skills = skills
            db.session.commit()
            flash('Profile setup complete! Welcome to CloudRoom 🎉', 'success')
            return redirect(url_for('profile'))

        return render_template('profile_setup.html', user=user)

    @app.route('/hackathons')
    def hackathons():
        """Render the hackathons page."""
        return render_template('hackathons.html')


    # -------------------------
    # Events
    # -------------------------
    @app.route('/events')
    def events():
        upcoming = Event.query.order_by(Event.date).all()
        return render_template('events.html', events=upcoming)

    @app.route('/my_registrations')
    @login_required
    def my_registrations():
        try:
            regs = current_user.registrations.order_by(Registration.created_at.desc()).all()
        except Exception:
            regs = []
        return render_template('my_registrations.html', registrations=regs)

    @app.route('/register_event/<int:event_id>', methods=['POST'])
    @login_required
    def register_event(event_id):
        ev = Event.query.get_or_404(event_id)
        existing = Registration.query.filter_by(user_id=current_user.id, event_id=ev.id).first()
        if existing:
            flash('You have already registered for this event.', 'info')
            return redirect(url_for('my_registrations'))
        reg = Registration(user_id=current_user.id, event_id=ev.id)
        db.session.add(reg)
        db.session.commit()
        flash('Registration saved. Redirecting to event form...', 'success')
        if getattr(ev, 'register_url', None):
            return redirect(ev.register_url)
        return redirect(url_for('my_registrations'))

    # -------------------------
    # Clubs / Chapters
    # -------------------------
    @app.route('/clubs')
    def clubs():
        clubs_ = Club.query.order_by(Club.name).all()
        return render_template('clubs.html', clubs=clubs_)

    @app.route('/clubs/<int:club_id>')
    def club_detail(club_id):
        club = Club.query.get(club_id)
        if not club:
            abort(404)

        def normalize_url(u):
            if not u:
                return u
            u = u.strip()
            if not u.startswith(('http://', 'https://')):
                return 'https://' + u
            return u

        club.contact = normalize_url(club.contact)
        club.website = normalize_url(club.website)
        return render_template('club_detail.html', club=club)

    @app.route('/chapters')
    def chapters():
        chapters_ = StudentChapter.query.order_by(StudentChapter.name).all()
        return render_template('chapters.html', chapters=chapters_)

    @app.route('/chapters/<int:chapter_id>')
    def chapter_detail(chapter_id):
        chapter = StudentChapter.query.get(chapter_id)
        if not chapter:
            abort(404)
        contact = (chapter.contact or "").strip()
        if contact and not contact.startswith(('http://', 'https://')):
            contact = 'https://' + contact
        chapter.contact = contact
        return render_template('chapter_detail.html', chapter=chapter)

    # -------------------------
    # ProjectHub
    # -------------------------
    @app.route('/projecthub')
    def projecthub():
        all_projects = Project.query.order_by(Project.created_at.desc()).all()
        return render_template('projecthub.html', projects=all_projects)

    @app.route('/create_project', methods=['GET', 'POST'])
    def create_project():
        if request.method == 'POST':
            title = request.form.get('title')
            description = request.form.get('description')
            github = request.form.get('github')
            owner_email = request.form.get('owner_email')

            owner = User.query.filter_by(email=owner_email).first()
            if not owner:
                owner = User(name=owner_email.split('@')[0], email=owner_email)
                db.session.add(owner)
                db.session.commit()

            p = Project(title=title, description=description, github=github, owner=owner)
            db.session.add(p)
            db.session.commit()
            flash('Project created', 'success')
            return redirect(url_for('projects'))

        return render_template('create_project.html')

    @app.route('/upload_project', methods=['GET', 'POST'])
    @login_required
    def upload_project():
        if request.method == 'POST':
            title = request.form.get('title')
            idea = request.form.get('idea')
            tech = request.form.get('tech')
            github = request.form.get('github')
            demo = request.form.get('demo')

            if not title or not idea:
                flash("Project title and idea are required.", "danger")
                return redirect(url_for('upload_project'))

            p = Project(
                title=title,
                description=idea + (f"\n\nTech Stack: {tech}" if tech else ""),
                github=github,
                owner=current_user
            )
            if demo:
                p.description += f"\n\nDemo Video: {demo}"

            db.session.add(p)
            db.session.commit()
            flash("Project uploaded successfully!", "success")
            return redirect(url_for('projecthub'))

        return render_template('upload_project.html')

    # -------------------------
    # TeamUp
    # -------------------------
    @app.route('/teamup')
    def teamup():
        teams = Team.query.order_by(Team.id.desc()).all()
        return render_template('teamup.html', teams=teams)

    # NOTE: keep only ONE create-team endpoint (no duplicates!)
    @app.route('/team/create', methods=['GET', 'POST'])
    @login_required
    def team_create():
        if request.method == 'POST':
            name = request.form['name'].strip()
            description = request.form.get('description', '').strip()
            size_limit = int(request.form.get('size_limit', '4'))

            if not name:
                flash("Team name is required.", "danger")
                return redirect(url_for('team_create'))

            team = Team(
                name=name,
                description=description,
                leader_id=current_user.id,
                size_limit=size_limit
            )
            # creator joins as first member
            team.members.append(current_user)

            db.session.add(team)
            db.session.commit()
            flash("Team created successfully!", "success")
            return redirect(url_for('teamup'))

        return render_template('create_team.html')

    @app.route('/teamup/<int:team_id>')
    def view_team(team_id):
        team = Team.query.get_or_404(team_id)
        # pending join requests for this team (leader will see controls on page)
        pending_requests = TeamJoinRequest.query.filter_by(team_id=team.id, status='pending').all()
        return render_template('view_team.html', team=team, pending_requests=pending_requests)

    # ----- Invite flow (invite by username) -----
    @app.route('/teamup/<int:team_id>/invite', methods=['POST'])
    @login_required
    def invite_user(team_id):
        team = Team.query.get_or_404(team_id)

        # only leader can invite (optional; remove if not required)
        if current_user.id != team.leader_id:
            abort(403)

        username = request.form.get("username", "").strip()
        user = User.query.filter_by(username=username).first()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('view_team', team_id=team_id))

        if user in team.members:
            flash("User is already in the team.", "info")
            return redirect(url_for('view_team', team_id=team_id))

        existing = TeamInvite.query.filter_by(team_id=team.id, user_id=user.id).first()
        if existing:
            flash("User already invited.", "warning")
            return redirect(url_for('view_team', team_id=team_id))

        invite = TeamInvite(team_id=team.id, user_id=user.id, sender_id=current_user.id)
        db.session.add(invite)
        db.session.commit()
        flash("Invitation sent.", "success")
        return redirect(url_for('view_team', team_id=team_id))

    @app.route('/teamup/invitations')
    @login_required
    def team_invitations():
        invites = TeamInvite.query.filter_by(user_id=current_user.id).all()
        return render_template('team_invitations.html', invites=invites)

    @app.route('/teamup/invite/<int:invite_id>/accept')
    @login_required
    def accept_invite(invite_id):
        invite = TeamInvite.query.get_or_404(invite_id)
        team = invite.team
        # size limit check
        if len(team.members) >= team.size_limit:
            flash("Team is full!", "danger")
            return redirect(url_for('team_invitations'))
        team.members.append(current_user)
        db.session.delete(invite)
        db.session.commit()
        flash("You joined the team!", "success")
        return redirect(url_for('teamup'))

    @app.route('/teamup/invite/<int:invite_id>/reject')
    @login_required
    def reject_invite(invite_id):
        invite = TeamInvite.query.get_or_404(invite_id)
        db.session.delete(invite)
        db.session.commit()
        flash("Invitation rejected.", "info")
        return redirect(url_for('team_invitations'))

    # ----- Join request flow (user asks to join; leader accepts/rejects) -----
    @app.route('/team/<int:team_id>/join', methods=['POST'])
    @login_required
    def request_join(team_id):
        team = Team.query.get_or_404(team_id)

        if current_user in team.members:
            flash("You are already in this team!", "info")
            return redirect(url_for('view_team', team_id=team_id))

        if len(team.members) >= team.size_limit:
            flash("Team is full!", "danger")
            return redirect(url_for('view_team', team_id=team_id))

        existing = TeamJoinRequest.query.filter_by(
            team_id=team_id, sender_id=current_user.id, status='pending'
        ).first()
        if existing:
            flash("Join request already sent!", "warning")
            return redirect(url_for('view_team', team_id=team_id))

        req = TeamJoinRequest(team_id=team_id, sender_id=current_user.id, status='pending')
        db.session.add(req)
        db.session.commit()
        flash("Join request sent!", "success")
        return redirect(url_for('view_team', team_id=team_id))

    @app.route('/team/join/<int:req_id>/accept')
    @login_required
    def accept_join(req_id):
        req = TeamJoinRequest.query.get_or_404(req_id)
        team = req.team

        if current_user.id != team.leader_id:
            abort(403)

        if len(team.members) >= team.size_limit:
            flash("Cannot accept — team is full!", "danger")
            return redirect(url_for('view_team', team_id=team.id))

        team.members.append(req.sender)
        req.status = "accepted"
        db.session.commit()
        flash("Member added!", "success")
        return redirect(url_for('view_team', team_id=team.id))

    @app.route('/team/join/<int:req_id>/reject')
    @login_required
    def reject_join(req_id):
        req = TeamJoinRequest.query.get_or_404(req_id)
        team = req.team
        if current_user.id != team.leader_id:
            abort(403)
        req.status = "rejected"
        db.session.commit()
        flash("Request rejected.", "info")
        return redirect(url_for('view_team', team_id=team.id))

    # -------------------------
    # Auth
    # -------------------------
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'GET':
            return render_template('login.html')

        username_or_email = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username_or_email or not password:
            flash('Please enter username/email and password', 'warning')
            return redirect(url_for('login'))

        user = User.query.filter(
            (User.username == username_or_email) | (User.email == username_or_email)
        ).first()

        if not user or not check_password_hash(user.password_hash, password):
            flash('Invalid username/email or password', 'danger')
            return redirect(url_for('login'))

        login_user(user)
        flash('Logged in successfully', 'success')
        next_page = request.args.get('next')
        return redirect(next_page or url_for('profile'))

    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        flash('Logged out successfully.', 'info')
        return redirect(url_for('index'))

    @app.route('/signup', methods=['GET', 'POST'])
    def signup():
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            mobile = request.form.get('mobile', '').strip()
            email = request.form.get('email', '').strip()
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')

            if not all([name, mobile, email, username, password]):
                flash('Please fill all required fields.', 'danger')
                return redirect(url_for('signup'))

            if not MOBILE_RE.match(mobile):
                flash('Mobile must be exactly 10 digits.', 'danger')
                return redirect(url_for('signup'))

            if not EMAIL_RE.match(email):
                flash('Invalid email address.', 'danger')
                return redirect(url_for('signup'))

            if not PASSWORD_RE.match(password):
                flash('Password must be at least 8 chars incl. upper, lower, number & special char.', 'danger')
                return redirect(url_for('signup'))

            if User.query.filter_by(email=email).first():
                flash('Email already registered.', 'danger')
                return redirect(url_for('signup'))
            if User.query.filter_by(username=username).first():
                flash('Username already taken.', 'danger')
                return redirect(url_for('signup'))

            user = User(name=name, mobile=mobile, email=email, username=username)
            user.password_hash = generate_password_hash(password)
            db.session.add(user)
            db.session.commit()

            login_user(user)
            flash('Account created and logged in. Welcome!', 'success')
            try:
                return redirect(url_for('profile_setup', user_id=user.id))
            except Exception:
                return redirect(url_for('profile'))

        return render_template('signup.html')

    # -------------------------
    # Files / exports
    # -------------------------
    @app.route('/uploads/<path:filename>')
    def uploaded_file(filename):
        upload_folder = current_app.config.get('UPLOAD_FOLDER')
        if not upload_folder:
            abort(404)
        return send_from_directory(upload_folder, filename, as_attachment=False)

    @app.route('/users')
    def list_users():
        users = User.query.order_by(User.created_at.desc()).all()
        return render_template('users.html', users=users)

    @app.route('/export_users')
    def export_users():
        users = User.query.order_by(User.id).all()
        fieldnames = [
            'id','username','name','email','mobile','roll_number',
            'codechef','hackerrank','leetcode',
            'college','branch','year','skills',
            'resume_filename','certificates_filename','created_at'
        ]
        si = io.StringIO()
        writer = csv.DictWriter(si, fieldnames=fieldnames)
        writer.writeheader()
        for u in users:
            writer.writerow({
                'id': u.id,
                'username': u.username,
                'name': u.name,
                'email': u.email,
                'mobile': u.mobile or '',
                'roll_number': u.roll_number or '',
                'codechef': getattr(u, 'codechef', '') or '',
                'hackerrank': getattr(u, 'hackerrank', '') or '',
                'leetcode': getattr(u, 'leetcode', '') or '',
                'college': u.college or '',
                'branch': u.branch or '',
                'year': u.year or '',
                'skills': u.skills or '',
                'resume_filename': getattr(u, 'resume_filename', '') or '',
                'certificates_filename': getattr(u, 'certificates_filename', '') or '',
                'created_at': u.created_at.isoformat() if getattr(u, 'created_at', None) else '',
            })
        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = "attachment; filename=cloudroom_users.csv"
        output.headers["Content-type"] = "text/csv"
        return output

    # -------------------------
    # Leaderboard (sample)
    # -------------------------
    LEADERBOARD_QUERY = """
    WITH per_user AS (
      SELECT
        u.id AS user_id,
        u.username,
        COALESCE(MAX(CASE WHEN p.slug = 'hackerrank' THEN ps.score END), 0) AS hackerrank_score,
        COALESCE(MAX(CASE WHEN p.slug = 'codechef'   THEN ps.score END), 0) AS codechef_score,
        COALESCE(MAX(CASE WHEN p.slug = 'leetcode'   THEN ps.score END), 0) AS leetcode_score
      FROM users u
      LEFT JOIN platform_scores ps ON ps.user_id = u.id
      LEFT JOIN platforms p ON p.id = ps.platform_id
      GROUP BY u.id, u.username
    ),
    with_total AS (
      SELECT
        user_id, username,
        hackerrank_score, codechef_score, leetcode_score,
        (hackerrank_score + codechef_score + leetcode_score) AS total_score
      FROM per_user
    )
    SELECT
      user_id, username,
      hackerrank_score, codechef_score, leetcode_score,
      total_score,
      RANK() OVER (ORDER BY total_score DESC) AS rank
    FROM with_total
    ORDER BY total_score DESC
    LIMIT :limit OFFSET :offset;
    """

    @app.route("/leaderboard")
    def leaderboard():
        limit = 100
        offset = 0
        rows = []
        try:
            res = db.session.execute(text(LEADERBOARD_QUERY), {"limit": limit, "offset": offset})
            rows = [dict(r) for r in res.mappings().all()]
        except Exception:
            app.logger.exception("Leaderboard query failed; returning empty list.")
            rows = []
        return render_template("leaderboard.html", rows=rows)

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
