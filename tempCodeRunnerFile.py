    @login_required
    def reject_invite(invite_id):
        from models import TeamInvite

        invite = TeamInvite.query.get_or_404(invite_id)
        db.session.delete(invite)
        db.session.commit()

        flash("Invitation rejected.", "info")
        return redirect(url_for('team_invitations'))
