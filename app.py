from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'placement_portal_2026_iitm'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///placement.db'
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)

class Company(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(150), nullable=False)
    about = db.Column(db.Text, default='')
    website = db.Column(db.String(200), default='')
    hr_name = db.Column(db.String(100), nullable=False)
    hr_email = db.Column(db.String(120), nullable=False)
    hr_phone = db.Column(db.String(20), default='')
    approval_status = db.Column(db.String(20), default='pending')
    is_blacklisted = db.Column(db.Boolean, default=False)
    registered_on = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='company_profile')

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    full_name = db.Column(db.String(100), nullable=False)
    roll_number = db.Column(db.String(30), unique=True, nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), default='')
    department = db.Column(db.String(100), default='')
    cgpa = db.Column(db.Float, default=0.0)
    resume_file = db.Column(db.String(300), default='')
    is_blacklisted = db.Column(db.Boolean, default=False)
    registered_on = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='student_profile')

class PlacementDrive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'))
    title = db.Column(db.String(200), nullable=False)
    job_desc = db.Column(db.Text, default='')
    eligibility = db.Column(db.Text, default='')
    min_cgpa = db.Column(db.Float, default=0.0)
    job_location = db.Column(db.String(100), default='')
    package = db.Column(db.String(50), default='')
    last_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='pending')
    posted_on = db.Column(db.DateTime, default=datetime.utcnow)
    company = db.relationship('Company', backref='drives')

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    drive_id = db.Column(db.Integer, db.ForeignKey('placement_drive.id'))
    applied_on = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='applied')
    student = db.relationship('Student', backref='applications')
    drive = db.relationship('PlacementDrive', backref='applications')
    __table_args__ = (db.UniqueConstraint('student_id', 'drive_id'),)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif current_user.role == 'company':
            return redirect(url_for('company_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        uname = request.form['username']
        pwd = request.form['password']
        found_user = User.query.filter_by(username=uname).first()
        if found_user and check_password_hash(found_user.password_hash, pwd):
            if found_user.role == 'company':
                comp = Company.query.filter_by(user_id=found_user.id).first()
                if comp and comp.approval_status != 'approved':
                    flash('Your company account is pending admin approval.')
                    return redirect(url_for('login'))
                if comp and comp.is_blacklisted:
                    flash('This company account has been blacklisted by admin.')
                    return redirect(url_for('login'))
            if found_user.role == 'student':
                stu = Student.query.filter_by(user_id=found_user.id).first()
                if stu and stu.is_blacklisted:
                    flash('Your student account has been blacklisted.')
                    return redirect(url_for('login'))
            login_user(found_user)
            return redirect(url_for('index'))
        flash('Incorrect username or password. Please try again.')
    return render_template('auth/login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        chosen_role = request.form['role']
        uname = request.form['username']
        mail = request.form['email']
        pwd = request.form['password']
        if User.query.filter_by(username=uname).first():
            flash('That username is already taken. Try another one.')
            return redirect(url_for('register'))
        new_user = User(username=uname, email=mail, role=chosen_role,
                    password_hash=generate_password_hash(pwd))
        db.session.add(new_user)
        db.session.flush()
        if chosen_role == 'company':
            new_comp = Company(user_id=new_user.id,
                          name=request.form['company_name'],
                          hr_name=request.form['hr_name'],
                          hr_email=request.form['hr_email'],
                          hr_phone=request.form.get('hr_phone', ''),
                          website=request.form.get('website', ''),
                          about=request.form.get('description', ''))
            db.session.add(new_comp)
        else:
            cgpa_val = request.form.get('cgpa')
            if cgpa_val == '' or cgpa_val is None:
                final_cgpa = 0.0
            else:
                final_cgpa = float(cgpa_val)
            new_stu = Student(user_id=new_user.id,
                         full_name=request.form['student_name'],
                         roll_number=request.form['roll_number'],
                         email=mail,
                         phone=request.form.get('phone', ''),
                         department=request.form.get('branch', ''),
                         cgpa=final_cgpa)
            db.session.add(new_stu)
        db.session.commit()
        flash('Registration successful! You can now log in.')
        return redirect(url_for('login'))
    return render_template('auth/register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    return render_template('admin/dashboard.html',
                          students=Student.query.all(),
                          companies=Company.query.all(),
                          drives=PlacementDrive.query.all(),
                          applications=Application.query.all())

@app.route('/admin/companies')
@login_required
def admin_companies():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    search = request.args.get('search', '')
    if search:
        companies = Company.query.filter(
            db.or_(Company.name.like(f'%{search}%'),
                   Company.id == search if search.isdigit() else False)
        ).all()
    else:
        companies = Company.query.all()
    return render_template('admin/companies.html', companies=companies, search=search)

@app.route('/admin/company/<int:id>/approve')
@login_required
def approve_company(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    comp = Company.query.get(id)
    comp.approval_status = 'approved'
    db.session.commit()
    flash('Company has been approved successfully.')
    return redirect(url_for('admin_companies'))

@app.route('/admin/company/<int:id>/reject')
@login_required
def reject_company(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    comp = Company.query.get(id)
    comp.approval_status = 'rejected'
    db.session.commit()
    flash('Company registration has been rejected.')
    return redirect(url_for('admin_companies'))

@app.route('/admin/company/<int:id>/blacklist')
@login_required
def blacklist_company(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    comp = Company.query.get(id)
    comp.is_blacklisted = not comp.is_blacklisted
    db.session.commit()
    if comp.is_blacklisted:
        flash('Company has been blacklisted.')
    else:
        flash('Company blacklist has been removed.')
    return redirect(url_for('admin_companies'))

@app.route('/admin/company/<int:id>/delete')
@login_required
def delete_company(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    comp = Company.query.get(id)
    linked_user = User.query.get(comp.user_id)
    db.session.delete(comp)
    if linked_user:
        db.session.delete(linked_user)
    db.session.commit()
    flash('Company and associated account have been removed.')
    return redirect(url_for('admin_companies'))

@app.route('/admin/students')
@login_required
def admin_students():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    search = request.args.get('search', '')
    if search:
        students = Student.query.filter(
            db.or_(Student.full_name.like(f'%{search}%'),
                   Student.roll_number.like(f'%{search}%'),
                   Student.phone.like(f'%{search}%'))
        ).all()
    else:
        students = Student.query.all()
    return render_template('admin/students.html', students=students, search=search)

@app.route('/admin/student/<int:id>/blacklist')
@login_required
def blacklist_student(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    stu = Student.query.get(id)
    stu.is_blacklisted = not stu.is_blacklisted
    db.session.commit()
    if stu.is_blacklisted:
        flash('Student has been blacklisted.')
    else:
        flash('Student blacklist has been removed.')
    return redirect(url_for('admin_students'))

@app.route('/admin/student/<int:id>/delete')
@login_required
def delete_student(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    stu = Student.query.get(id)
    linked_user = User.query.get(stu.user_id)
    db.session.delete(stu)
    if linked_user:
        db.session.delete(linked_user)
    db.session.commit()
    flash('Student record and account have been deleted.')
    return redirect(url_for('admin_students'))

@app.route('/admin/drives')
@login_required
def admin_drives():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    return render_template('admin/drives.html', drives=PlacementDrive.query.all())

@app.route('/admin/drive/<int:id>/approve')
@login_required
def approve_drive(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get(id)
    drive.status = 'approved'
    db.session.commit()
    flash('Placement drive has been approved.')
    return redirect(url_for('admin_drives'))

@app.route('/admin/drive/<int:id>/reject')
@login_required
def reject_drive(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get(id)
    drive.status = 'rejected'
    db.session.commit()
    flash('Placement drive has been rejected.')
    return redirect(url_for('admin_drives'))

@app.route('/admin/drive/<int:id>/delete')
@login_required
def admin_delete_drive(id):
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get(id)
    db.session.delete(drive)
    db.session.commit()
    flash('Placement drive has been deleted.')
    return redirect(url_for('admin_drives'))

@app.route('/admin/applications')
@login_required
def admin_applications():
    if current_user.role != 'admin':
        return redirect(url_for('index'))
    return render_template('admin/applications.html', applications=Application.query.all())


@app.route('/company')
@login_required
def company_dashboard():
    if current_user.role != 'company':
        return redirect(url_for('index'))
    comp = Company.query.filter_by(user_id=current_user.id).first()
    drives = PlacementDrive.query.filter_by(company_id=comp.id).all()
    return render_template('company/dashboard.html', company=comp, drives=drives)

@app.route('/company/profile', methods=['GET', 'POST'])
@login_required
def company_profile():
    if current_user.role != 'company':
        return redirect(url_for('index'))
    comp = Company.query.filter_by(user_id=current_user.id).first()
    if request.method == 'POST':
        comp.name = request.form['company_name']
        comp.about = request.form.get('description', '')
        comp.website = request.form.get('website', '')
        comp.hr_name = request.form['hr_name']
        comp.hr_email = request.form['hr_email']
        comp.hr_phone = request.form.get('hr_phone', '')
        db.session.commit()
        flash('Your company profile has been updated.')
        return redirect(url_for('company_profile'))
    return render_template('company/profile.html', company=comp)

@app.route('/company/drives')
@login_required
def company_drives():
    if current_user.role != 'company':
        return redirect(url_for('index'))
    comp = Company.query.filter_by(user_id=current_user.id).first()
    drives = PlacementDrive.query.filter_by(company_id=comp.id).all()
    return render_template('company/drives.html', drives=drives, company=comp)

@app.route('/company/drive/create', methods=['GET', 'POST'])
@login_required
def create_drive():
    if current_user.role != 'company':
        return redirect(url_for('index'))
    comp = Company.query.filter_by(user_id=current_user.id).first()
    if comp.approval_status != 'approved':
        flash('You can only create drives after your company is approved by admin.')
        return redirect(url_for('company_dashboard'))
    if request.method == 'POST':
        cgpa_input = request.form.get('min_cgpa')
        if cgpa_input == '' or cgpa_input is None:
            min_cgpa_val = 0.0
        else:
            min_cgpa_val = float(cgpa_input)
        new_drive = PlacementDrive(
            company_id=comp.id,
            title=request.form['title'],
            job_desc=request.form.get('description', ''),
            eligibility=request.form.get('eligibility', ''),
            min_cgpa=min_cgpa_val,
            job_location=request.form.get('location', ''),
            package=request.form.get('salary', ''),
            last_date=datetime.strptime(request.form['deadline'], '%Y-%m-%d').date())
        db.session.add(new_drive)
        db.session.commit()
        flash('Drive posted! It will go live once admin approves it.')
        return redirect(url_for('company_drives'))
    return render_template('company/create_drive.html')

@app.route('/company/drive/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_drive(id):
    if current_user.role != 'company':
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get(id)
    if request.method == 'POST':
        drive.title = request.form['title']
        drive.job_desc = request.form.get('description', '')
        drive.eligibility = request.form.get('eligibility', '')
        cgpa_input = request.form.get('min_cgpa')
        if cgpa_input == '' or cgpa_input is None:
            drive.min_cgpa = 0.0
        else:
            drive.min_cgpa = float(cgpa_input)
        drive.job_location = request.form.get('location', '')
        drive.package = request.form.get('salary', '')
        drive.last_date = datetime.strptime(request.form['deadline'], '%Y-%m-%d').date()
        db.session.commit()
        flash('Drive details updated successfully.')
        return redirect(url_for('company_drives'))
    return render_template('company/edit_drive.html', drive=drive)

@app.route('/company/drive/<int:id>/close')
@login_required
def close_drive(id):
    if current_user.role != 'company':
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get(id)
    drive.status = 'closed'
    db.session.commit()
    flash('Drive has been closed. No more applications will be accepted.')
    return redirect(url_for('company_drives'))

@app.route('/company/drive/<int:id>/delete')
@login_required
def delete_drive(id):
    if current_user.role != 'company':
        return redirect(url_for('index'))
    db.session.delete(PlacementDrive.query.get(id))
    db.session.commit()
    flash('Drive has been removed.')
    return redirect(url_for('company_drives'))

@app.route('/company/drive/<int:id>/applicants')
@login_required
def view_applicants(id):
    if current_user.role != 'company':
        return redirect(url_for('index'))
    drive = PlacementDrive.query.get(id)
    applicant_list = Application.query.filter_by(drive_id=id).all()
    return render_template('company/applicants.html', drive=drive, applications=applicant_list)

@app.route('/company/application/<int:id>/update', methods=['POST'])
@login_required
def update_application(id):
    if current_user.role != 'company':
        return redirect(url_for('index'))
    appl = Application.query.get(id)
    appl.status = request.form['status']
    db.session.commit()
    flash('Application status has been updated.')
    return redirect(url_for('view_applicants', id=appl.drive_id))


@app.route('/student')
@login_required
def student_dashboard():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    stu = Student.query.filter_by(user_id=current_user.id).first()
    open_drives = PlacementDrive.query.filter_by(status='approved').all()
    my_apps = Application.query.filter_by(student_id=stu.id).all()
    applied_ids = []
    for appl in my_apps:
        applied_ids.append(appl.drive_id)
    return render_template('student/dashboard.html', student=stu,
                          drives=open_drives, my_apps=my_apps, applied_ids=applied_ids)

@app.route('/student/profile', methods=['GET', 'POST'])
@login_required
def student_profile():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    stu = Student.query.filter_by(user_id=current_user.id).first()
    if request.method == 'POST':
        stu.full_name = request.form['name']
        stu.phone = request.form.get('phone', '')
        stu.department = request.form.get('branch', '')
        cgpa_val = request.form.get('cgpa')
        if cgpa_val == '' or cgpa_val is None:
            stu.cgpa = 0.0
        else:
            stu.cgpa = float(cgpa_val)
        if 'resume' in request.files and request.files['resume'].filename:
            uploaded = request.files['resume']
            safe_name = secure_filename(uploaded.filename)
            uploaded.save(os.path.join(app.config['UPLOAD_FOLDER'], safe_name))
            stu.resume_file = safe_name
        db.session.commit()
        flash('Your profile has been saved.')
        return redirect(url_for('student_profile'))
    return render_template('student/profile.html', student=stu)

@app.route('/student/drives')
@login_required
def student_drives():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    stu = Student.query.filter_by(user_id=current_user.id).first()
    open_drives = PlacementDrive.query.filter_by(status='approved').all()
    my_applications = Application.query.filter_by(student_id=stu.id).all()
    applied_ids = []
    for appl in my_applications:
        applied_ids.append(appl.drive_id)
    return render_template('student/drives.html', drives=open_drives, applied_ids=applied_ids, student=stu)

@app.route('/student/apply/<int:drive_id>')
@login_required
def apply_drive(drive_id):
    if current_user.role != 'student':
        return redirect(url_for('index'))
    stu = Student.query.filter_by(user_id=current_user.id).first()
    already_applied = Application.query.filter_by(student_id=stu.id, drive_id=drive_id).first()
    if already_applied:
        flash('You have already applied for this drive.')
        return redirect(url_for('student_drives'))
    drive = PlacementDrive.query.get(drive_id)
    if drive.status != 'approved':
        flash('This drive is no longer accepting applications.')
        return redirect(url_for('student_drives'))
    if stu.cgpa < drive.min_cgpa:
        flash('Sorry,You do not meet the minimum CGPA requirement for this drive.')
        return redirect(url_for('student_drives'))
    new_appl = Application(student_id=stu.id, drive_id=drive_id)
    db.session.add(new_appl)
    db.session.commit()
    flash('You have successfully applied for this drive!')
    return redirect(url_for('student_applications'))

@app.route('/student/applications')
@login_required
def student_applications():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    stu = Student.query.filter_by(user_id=current_user.id).first()
    my_apps = Application.query.filter_by(student_id=stu.id).all()
    return render_template('student/applications.html', applications=my_apps)

@app.route('/student/history')
@login_required
def student_history():
    if current_user.role != 'student':
        return redirect(url_for('index'))
    stu = Student.query.filter_by(user_id=current_user.id).first()
    past_apps = Application.query.filter_by(student_id=stu.id).filter(
        Application.status.in_(['selected', 'rejected'])).all()
    return render_template('student/history.html', applications=past_apps)

@app.route('/resume/<filename>')
@login_required
def download_resume(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


with app.app_context():
    db.create_all()
    if not User.query.filter_by(role='admin').first():
        default_admin = User(
            username='admin',
            email='admin@placement.com',
            role='admin',
            password_hash=generate_password_hash('admin123'))
        db.session.add(default_admin)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)
