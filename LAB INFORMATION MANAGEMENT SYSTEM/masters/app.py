from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import re
import uuid 
import mysql.connector
from mysql.connector import Error
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Database configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'Divi@1810', 
    'database': 'healthcare_data_manage111_db'
    
}

def get_db_connection():
    try:
        connection = mysql.connector.connect(**db_config)
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_id = request.form['user_id']
        password = request.form['password']
        selected_institution = request.form.get('institution_name', '')
        selected_role = request.form.get('role', '')
        
        try:
            connection = get_db_connection()
            if not connection:
                return render_template('login.html', error='Database connection failed')
            
            with connection.cursor(dictionary=True) as cursor:
                query = """
                SELECT u.*, r.role_name, i.institution_name 
                FROM users u 
                JOIN roles r ON u.role_id = r.role_id 
                LEFT JOIN institutions i ON u.institution_id = i.institution_id 
                WHERE u.user_id = %s AND u.password = %s AND u.is_active = TRUE
                """
                cursor.execute(query, (user_id, password))
                user = cursor.fetchone()
                
                if not user:
                    return render_template('login.html', error='Invalid credentials')
                
                print(f"User found: {user}")
                print(f"User role: {user['role_name']}")
                
                actual_institution = user.get('institution_id', '')
                actual_role = user.get('role_name', '')
                
                if (selected_institution and selected_institution != actual_institution) or \
                   (selected_role and selected_role != actual_role):
                    return render_template('login.html', error='Role or institution mismatch')
                
                # Set session variables
                session['user_id'] = user['user_id']
                session['username'] = user['username']
                session['role'] = actual_role
                session['institution'] = user.get('institution_name', '')
                
                # Debug session (remove in production)
                print(f"Session set: {dict(session)}")
                
                # Role-based redirection
                role_redirects = {
                    'super_admin': 'super_admin_dashboard',
                    'admin': 'admin_dashboard',
                    'lab_admin': 'lab_admin_dashboard',
                    'doctor': 'doctor_dashboard',
                    'nurse': 'nurse_dashboard',
                    'technician': 'technician_dashboard',
                    'patient': 'patient_dashboard'
                }
                
                if actual_role.lower() in role_redirects:
                    return redirect(url_for(role_redirects[actual_role.lower()]))
                else:
                    return render_template('login.html', error='No dashboard available for your role')
        
        except Exception as e:
            print(f"Login error: {str(e)}")
            return render_template('login.html', error='Login error occurred')
        finally:
            if 'connection' in locals() and connection.is_connected():
                connection.close()
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/get_institution_role', methods=['POST'])
def get_institution_role():
    user_id = request.form['user_id']
    password = request.form['password']
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        query = """
        SELECT u.*, r.role_name, r.role_id, i.institution_id, i.institution_name 
        FROM users u 
        JOIN roles r ON u.role_id = r.role_id 
        LEFT JOIN institutions i ON u.institution_id = i.institution_id 
        WHERE u.user_id = %s AND u.password = %s AND u.is_active = TRUE
        """
        cursor.execute(query, (user_id, password))
        result = cursor.fetchone()
        cursor.close()
        connection.close()
        
        if result:
            return jsonify({
                'user_id': result['user_id'],
                'institution_id': result['institution_id'] if result['institution_id'] else '',
                'institution_name': result['institution_name'] if result['institution_name'] else '',
                'role_name': result['role_name'],
                'role_id': result['role_id']
            })
    
    return jsonify({'error': 'Invalid credentials'})

@app.route('/get_institutions')
def get_institutions():
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        query = "SELECT institution_id, institution_name FROM institutions WHERE is_active = TRUE"
        cursor.execute(query)
        institutions = cursor.fetchall()
        cursor.close()
        connection.close()
        return jsonify({'institutions': institutions})
    return jsonify({'error': 'Database connection failed'})

@app.route('/get_roles')
def get_roles():
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        query = "SELECT role_name FROM roles WHERE is_active = TRUE"
        cursor.execute(query)
        roles = cursor.fetchall()
        cursor.close()
        connection.close()
        return jsonify({'roles': roles})
    return jsonify({'error': 'Database connection failed'})

@app.route('/validate_credentials', methods=['POST'])
def validate_credentials():
    user_id = request.form['user_id']
    password = request.form['password']
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        query = """
        SELECT u.institution_id, i.institution_name, r.role_name 
        FROM users u 
        JOIN roles r ON u.role_id = r.role_id 
        LEFT JOIN institutions i ON u.institution_id = i.institution_id 
        WHERE u.user_id = %s AND u.password = %s AND u.is_active = TRUE
        """
        cursor.execute(query, (user_id, password))
        result = cursor.fetchone()
        cursor.close()
        connection.close()
        
        if result:
            return jsonify({
                'institution_id': result['institution_id'],
                'institution_name': result['institution_name'] if result['institution_name'] else '',
                'role_name': result['role_name']
            })
    
    return jsonify({'error': 'Invalid credentials'})

# Super Admin Routes
@app.route('/super_admin/dashboard')
def super_admin_dashboard():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))
    
    return render_template('super_admin_dashboard.html', 
                         username=session['username'], 
                         role=session['role'])

@app.route('/super_admin/get_next_establishment_id')
def get_next_establishment_id():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return jsonify({'error': 'Unauthorized'}), 401

    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500

    try:
        cursor = connection.cursor()
        # Get the maximum institution ID
        cursor.execute("SELECT MAX(CAST(SUBSTRING(institution_id, 5) AS UNSIGNED)) FROM institutions")
        max_id = cursor.fetchone()[0]
        next_id = f"INST{max_id + 1:03d}" if max_id else "INST001"
        return jsonify({'next_id': next_id})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/super_admin/facility', methods=['GET', 'POST'])
def manage_facility():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))

    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return redirect(url_for('super_admin_dashboard'))
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        if request.method == 'POST':
            action = request.form.get('action')
            institution_id = request.form.get('establishment_id')
            
            if action == 'add':
                # Collect form data
                form_data = {
                    'institution_id': request.form.get('establishment_id'),
                    'institution_name': request.form.get('institution_name'),
                    'institution_type': request.form.get('institution_type'),
                    'phone_number': request.form.get('phone_number'),
                    'email': request.form.get('email'),
                    'address_line1': request.form.get('address_line1'),
                    'address_line2': request.form.get('address_line2', ''),
                    'city': request.form.get('city'),
                    'state': request.form.get('state'),
                    'pin_code': request.form.get('pincode'),
                    'lab_available': 1 if request.form.get('lab_available') == '1' else 0,
                    'is_active': 1  # New facilities are active by default
                }
                
                # Validate required fields
                required_fields = ['institution_id', 'institution_name', 'institution_type',
                                  'phone_number', 'email', 'address_line1', 'city', 'state', 'pin_code']
                missing_fields = [field for field in required_fields if not form_data[field]]
                
                if missing_fields:
                    flash(f'Missing required fields: {", ".join(missing_fields)}', 'error')
                    return redirect(url_for('manage_facility'))
                
                # Insert into institutions table
                cursor.execute("""
                INSERT INTO institutions (
                    institution_id, institution_name, institution_type, phone_number, email,
                    address_line1, address_line2, city, state, pin_code, lab_available, is_active
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    form_data['institution_id'],
                    form_data['institution_name'],
                    form_data['institution_type'],
                    form_data['phone_number'],
                    form_data['email'],
                    form_data['address_line1'],
                    form_data['address_line2'],
                    form_data['city'],
                    form_data['state'],
                    form_data['pin_code'],
                    form_data['lab_available'],
                    form_data['is_active']
                ))
                
                connection.commit()
                flash('Facility created successfully!', 'success')
                return redirect(url_for('manage_facility'))
            
            elif action == 'edit':
                form_data = {
                    'institution_name': request.form.get('institution_name'),
                    'institution_type': request.form.get('institution_type'),
                    'phone_number': request.form.get('phone_number'),
                    'email': request.form.get('email'),
                    'address_line1': request.form.get('address_line1'),
                    'address_line2': request.form.get('address_line2', ''),
                    'city': request.form.get('city'),
                    'state': request.form.get('state'),
                    'pin_code': request.form.get('pincode'),
                    'lab_available': 1 if request.form.get('lab_available') == '1' else 0,
                    'institution_id': institution_id
                }
                
                # Update institution
                cursor.execute("""
                UPDATE institutions 
                SET institution_name = %s, institution_type = %s, phone_number = %s, 
                    email = %s, address_line1 = %s, address_line2 = %s, 
                    city = %s, state = %s, pin_code = %s, lab_available = %s
                WHERE institution_id = %s
                """, (
                    form_data['institution_name'],
                    form_data['institution_type'],
                    form_data['phone_number'],
                    form_data['email'],
                    form_data['address_line1'],
                    form_data['address_line2'],
                    form_data['city'],
                    form_data['state'],
                    form_data['pin_code'],
                    form_data['lab_available'],
                    form_data['institution_id']
                ))
                
                connection.commit()
                flash('Facility updated successfully!', 'success')
                return redirect(url_for('manage_facility'))
            
            elif action in ['activate', 'deactivate']:
                is_active = 1 if action == 'activate' else 0
                cursor.execute("""
                UPDATE institutions 
                SET is_active = %s 
                WHERE institution_id = %s
                """, (is_active, institution_id))
                connection.commit()
                flash(f'Facility {action}d successfully!', 'success')
                return redirect(url_for('manage_facility'))
        
        # Fetch all facilities
        cursor.execute("SELECT * FROM institutions ORDER BY institution_id")
        facilities = cursor.fetchall()
        
    except Exception as e:
        connection.rollback()
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('manage_facility'))
    finally:
        cursor.close()
        connection.close()
    
    return render_template('manage_facility.html', 
                         facilities=facilities,
                         username=session['username'], 
                         role=session['role'])

@app.route('/super_admin/get_facility_details')
def get_facility_details():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    institution_id = request.args.get('establishment_id')
    if not institution_id:
        return jsonify({'error': 'Institution ID required'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM institutions WHERE institution_id = %s", (institution_id,))
        
        facility = cursor.fetchone()
        if not facility:
            return jsonify({'error': 'Facility not found'}), 404
        
        return jsonify(facility)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/super_admin/facility_type')
def manage_facility_type():
    if 'user_id' not in session or session.get('role') != 'super_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return redirect(url_for('login'))
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT institution_id AS type_id,
                   institution_name AS type_name,
                   phone_number,
                   email,
                   address_line1,
                   address_line2,
                   city,
                   state,
                   pin_code,
                   is_active
            FROM institutions
            WHERE institution_type = 'FACILITY_TYPE'
        """)
        facility_types = cursor.fetchall()
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
        return render_template('manage_facility_type.html', facility_types=[])
    finally:
        cursor.close()
        connection.close()
    
    return render_template('manage_facility_type.html', 
                         facility_types=facility_types,
                         username=session['username'], 
                         role=session['role'])

@app.route('/super_admin/get_facility_type_details')
def get_facility_type_details():
    if 'user_id' not in session or session.get('role') != 'super_admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    type_id = request.args.get('type_id')
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT institution_id AS type_id,
                   institution_name AS type_name,
                   phone_number,
                   email,
                   address_line1,
                   address_line2,
                   city,
                   state,
                   pin_code
            FROM institutions
            WHERE institution_id = %s AND institution_type = 'FACILITY_TYPE'
        """, (type_id,))
        facility_type = cursor.fetchone()
        
        if not facility_type:
            return jsonify({'error': 'Facility type not found'}), 404
        
        return jsonify(facility_type)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/super_admin/facility_type', methods=['POST'])
def save_facility_type():
    if 'user_id' not in session or session.get('role') != 'super_admin':
        return redirect(url_for('login'))
    
    action = request.form.get('action')
    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return redirect(url_for('manage_facility_type'))
    
    try:
        cursor = connection.cursor()
        
        if action == 'add':
            # Auto-generate ID if not provided
            type_id = request.form.get('type_id')
            if not type_id:
                cursor.execute("SELECT MAX(CAST(SUBSTRING(institution_id, 3) AS UNSIGNED)) FROM institutions")
                max_id = cursor.fetchone()[0] or 0
                type_id = f"FT{str(max_id + 1).zfill(4)}"
            
            # Validate required fields
            if not request.form.get('type_name'):
                flash('Type Name is required', 'error')
                return redirect(url_for('manage_facility_type'))
            
            # Insert new facility type
            cursor.execute("""
                INSERT INTO institutions (
                    institution_id, 
                    institution_name, 
                    institution_type,
                    phone_number, 
                    email, 
                    address_line1, 
                    address_line2, 
                    city, 
                    state, 
                    pin_code,
                    lab_available,
                    is_active
                ) VALUES (%s, %s, 'FACILITY_TYPE', %s, %s, %s, %s, %s, %s, %s, 0, 1)
            """, (
                type_id,
                request.form.get('type_name'),
                request.form.get('phone_number'),
                request.form.get('email'),
                request.form.get('address_line1'),
                request.form.get('address_line2'),
                request.form.get('city'),
                request.form.get('state'),
                request.form.get('pin_code')
            ))
            connection.commit()
            flash('Facility type added successfully', 'success')
        
        elif action == 'edit':
            type_id = request.form.get('type_id')
            if not type_id:
                flash('Type ID is required for editing', 'error')
                return redirect(url_for('manage_facility_type'))
            
            # Update facility type
            cursor.execute("""
                UPDATE institutions SET
                    institution_name = %s,
                    phone_number = %s,
                    email = %s,
                    address_line1 = %s,
                    address_line2 = %s,
                    city = %s,
                    state = %s,
                    pin_code = %s
                WHERE institution_id = %s AND institution_type = 'FACILITY_TYPE'
            """, (
                request.form.get('type_name'),
                request.form.get('phone_number'),
                request.form.get('email'),
                request.form.get('address_line1'),
                request.form.get('address_line2'),
                request.form.get('city'),
                request.form.get('state'),
                request.form.get('pin_code'),
                type_id
            ))
            connection.commit()
            flash('Facility type updated successfully', 'success')
        
        elif action == 'deactivate' or action == 'activate':
            type_id = request.form.get('type_id')
            if not type_id:
                flash('Type ID is required', 'error')
                return redirect(url_for('manage_facility_type'))
            
            new_status = 1 if action == 'activate' else 0
            
            # Check if any facilities are using this type
            if new_status == 0:
                cursor.execute("""
                    SELECT COUNT(*) FROM institutions 
                    WHERE institution_type = %s AND is_active = 1
                """, (type_id,))
                count = cursor.fetchone()[0]
                if count > 0:
                    flash('Cannot deactivate - facilities are using this type', 'error')
                    return redirect(url_for('manage_facility_type'))
            
            # Update status
            cursor.execute("""
                UPDATE institutions SET is_active = %s
                WHERE institution_id = %s AND institution_type = 'FACILITY_TYPE'
            """, (new_status, type_id))
            connection.commit()
            
            status_msg = 'activated' if new_status == 1 else 'deactivated'
            flash(f'Facility type {status_msg} successfully', 'success')
    
    except mysql.connector.Error as err:
        connection.rollback()
        flash(f'Database error: {err}', 'error')
    except Exception as e:
        connection.rollback()
        flash(f'An error occurred: {str(e)}', 'error')
    finally:
        cursor.close()
        connection.close()
    
    return redirect(url_for('manage_facility_type'))

@app.route('/super_admin/role_master', methods=['GET', 'POST'])
def manage_roles():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)

        if request.method == 'POST':
            action = request.form.get('action')

            if action == 'add':
                role_name = request.form['rolename']

                # Fetch the highest existing ROLE ID
                cursor.execute("SELECT role_id FROM roles WHERE role_id LIKE 'ROLE%' ORDER BY role_id DESC LIMIT 1")
                last_role = cursor.fetchone()

                if last_role:
                    match = re.search(r'ROLE(\d+)', last_role['role_id'])
                    last_number = int(match.group(1)) if match else 0
                else:
                    last_number = 0

                new_number = last_number + 1
                new_role_id = f"ROLE{new_number:03d}"

                # Insert new role
                insert_query = "INSERT INTO roles (role_id, role_name, is_active) VALUES (%s, %s, TRUE)"
                cursor.execute(insert_query, (new_role_id, role_name))
                connection.commit()

            elif action == 'edit':
                role_id = request.form['role_id']
                role_name = request.form['rolename']
                update_query = "UPDATE roles SET role_name = %s WHERE role_id = %s"
                cursor.execute(update_query, (role_name, role_id))
                connection.commit()

            elif action == 'deactivate':
                role_id = request.form['role_id']
                deactivate_query = "UPDATE roles SET is_active = FALSE WHERE role_id = %s"
                cursor.execute(deactivate_query, (role_id,))
                connection.commit()

            elif action == 'activate':
                role_id = request.form['role_id']
                activate_query = "UPDATE roles SET is_active = TRUE WHERE role_id = %s"
                cursor.execute(activate_query, (role_id,))
                connection.commit()

        # Fetch all roles
        cursor.execute("SELECT role_id, role_name, is_active FROM roles")
        roles = cursor.fetchall()

        cursor.close()
        connection.close()

        return render_template('manage_roles.html',
                               roles=roles,
                               username=session['username'],
                               role=session['role'])

@app.route('/super_admin/create_super_admin', methods=['GET', 'POST'])
def create_super_admin():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))

    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('super_admin_dashboard'))

    try:
        cursor = connection.cursor(dictionary=True)

        if request.method == 'POST':
            try:
                user_id = request.form['user_id'].strip().upper()
                username = request.form['username'].strip()
                password = request.form['password']
                date_of_birth = request.form['date_of_birth']
                sex = request.form['sex']
                qualification = request.form['qualification']
                aadhaar_number = request.form['aadhaar_number']

                # Validation
                if not all([user_id, username, password, date_of_birth, sex, qualification, aadhaar_number]):
                    flash('All required fields must be filled', 'error')
                    return redirect(url_for('create_super_admin'))

                # Check existing user
                cursor.execute("SELECT 1 FROM users WHERE user_id = %s OR username = %s", (user_id, username))
                if cursor.fetchone():
                    flash('User ID or Username already exists', 'error')
                    return redirect(url_for('create_super_admin'))

                # Start transaction (only if not already in progress)
                if not connection.in_transaction:
                    connection.start_transaction()

                # Insert into users table
                cursor.execute("""
                    INSERT INTO users (user_id, username, password, role_id, institution_id, is_active)
                    VALUES (%s, %s, %s, 'ROLE001', 'INST005', TRUE)
                """, (user_id, username, password))

                # Insert into user_details table
                cursor.execute("""
                    INSERT INTO user_details (
                        user_id, date_of_birth, sex, qualification, aadhaar_number)
                    VALUES (%s, %s, %s, %s, %s)
                """, (user_id, date_of_birth, sex, qualification, aadhaar_number))

                connection.commit()
                flash('Super admin created successfully!', 'success')
                return redirect(url_for('create_super_admin'))

            except Exception as e:
                if connection.in_transaction:
                    connection.rollback()
                flash(f'Error creating super admin: {str(e)}', 'error')
                return redirect(url_for('create_super_admin'))

        # GET: Load all super admins
        cursor.execute("""
            SELECT u.user_id, u.username, u.created_at, 
                   ud.date_of_birth, ud.sex, ud.qualification, ud.aadhaar_number
            FROM users u
            JOIN user_details ud ON u.user_id = ud.user_id
            WHERE u.role_id = 'ROLE001'
            ORDER BY u.created_at DESC
        """)
        super_admins = cursor.fetchall()

        return render_template('create_super_admin.html',
                               super_admins=super_admins,
                               username=session['username'],
                               role=session['role'])

    except Exception as e:
        flash(f'System error: {str(e)}', 'error')
        return redirect(url_for('super_admin_dashboard'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()


@app.route('/super_admin/update_super_admin', methods=['POST'])
def update_super_admin():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))

    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('create_super_admin'))

    try:
        cursor = connection.cursor(dictionary=True)
        user_id = request.form['user_id']
        
        # Get updated data
        username = request.form['username'].strip()
        password = request.form.get('password')
        date_of_birth = request.form['date_of_birth']
        sex = request.form['sex']
        qualification = request.form['qualification']
        aadhaar_number = request.form['aadhaar_number']

        # Start transaction only if not already in one
        if not connection.in_transaction:
            connection.start_transaction()

        # Update username if changed
        cursor.execute("SELECT username FROM users WHERE user_id = %s", (user_id,))
        current_username = cursor.fetchone()['username']
        
        if username != current_username:
            cursor.execute("SELECT 1 FROM users WHERE username = %s AND user_id != %s", (username, user_id))
            if cursor.fetchone():
                flash('Username already taken', 'error')
                if connection.in_transaction:
                    connection.rollback()
                return redirect(url_for('create_super_admin'))
            
            cursor.execute("UPDATE users SET username = %s WHERE user_id = %s", (username, user_id))

        # Update password if provided
        if password:
            cursor.execute("UPDATE users SET password = %s WHERE user_id = %s", (password, user_id))

        # Update user details
        cursor.execute("""
        UPDATE user_details 
        SET date_of_birth = %s, sex = %s, qualification = %s, aadhaar_number = %s
        WHERE user_id = %s
        """, (date_of_birth, sex, qualification, aadhaar_number, user_id))

        connection.commit()
        flash('Super admin updated successfully!', 'success')
        return redirect(url_for('create_super_admin'))

    except Exception as e:
        if connection.in_transaction:
            connection.rollback()
        flash(f'Error updating super admin: {str(e)}', 'error')
        return redirect(url_for('create_super_admin'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/super_admin/delete_super_admin', methods=['POST'])
def delete_super_admin():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))

    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('create_super_admin'))

    try:
        cursor = connection.cursor(dictionary=True)
        user_id = request.form['user_id']

        # Prevent self-deletion
        if user_id == session['user_id']:
            flash('You cannot delete your own account', 'error')
            return redirect(url_for('create_super_admin'))

        # Start transaction only if not already in one
        if not connection.in_transaction:
            connection.start_transaction()

        # Delete from user_details first
        cursor.execute("DELETE FROM user_details WHERE user_id = %s", (user_id,))
        
        # Then delete from users
        cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))

        connection.commit()
        flash('Super admin deleted successfully', 'success')
        return redirect(url_for('create_super_admin'))

    except Exception as e:
        if connection.in_transaction:
            connection.rollback()
        flash(f'Error deleting super admin: {str(e)}', 'error')
        return redirect(url_for('create_super_admin'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

# Add this route to initialize roles if needed
@app.route('/initialize_roles')
def initialize_roles():
    connection = get_db_connection()
    cursor = connection.cursor()
    try:
        # Create roles table if not exists
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS roles (
            role_id VARCHAR(20) PRIMARY KEY,
            role_name VARCHAR(50) NOT NULL
        )
        """)
        
        # Insert required roles
        roles = [
            ('ROLE001', 'Super Admin'),
            ('ROLE002', 'Admin'),
            ('ROLE003', 'Facility Admin'),
            ('ROLE004', 'Data Entry Operator'),
            ('ROLE005', 'Viewer')
        ]
        
        cursor.executemany("""
        INSERT IGNORE INTO roles (role_id, role_name)
        VALUES (%s, %s)
        """, roles)
        
        connection.commit()
        return "Roles initialized successfully!"
    except Exception as e:
        return f"Error: {str(e)}"
    finally:
        cursor.close()
        connection.close()

@app.route('/super_admin/create_admin', methods=['GET', 'POST'])
def create_admin():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('super_admin_dashboard'))

    try:
        cursor = connection.cursor(dictionary=True)
        
        if request.method == 'POST':
            try:
                # Get form data (only required fields)
                user_id = request.form['user_id'].strip().upper()
                username = request.form['username'].strip()
                password = request.form['password']
                date_of_birth = request.form['date_of_birth']
                sex = request.form['sex']
                qualification = request.form['qualification']
                aadhaar_number = request.form['aadhaar_number']
                institution_id = request.form['institution_id']

                # Validate data
                if not all([user_id, username, password, date_of_birth, sex, qualification, aadhaar_number, institution_id]):
                    flash('All required fields must be filled', 'error')
                    return redirect(url_for('create_admin'))

                # Check for existing user
                cursor.execute("SELECT 1 FROM users WHERE user_id = %s OR username = %s", (user_id, username))
                if cursor.fetchone():
                    flash('User ID or username already exists', 'error')
                    return redirect(url_for('create_admin'))

                # Start transaction
                if not connection.in_transaction:
                    connection.start_transaction()

                # Insert user with admin role (role_id = 'ROLE002')
                cursor.execute("""
                INSERT INTO users (user_id, username, password, institution_id, role_id, is_active, created_at)
                VALUES (%s, %s, %s, %s, 'ROLE002', TRUE, NOW())
                """, (user_id, username, password, institution_id))
                
                # Insert user details (only required fields)
                cursor.execute("""
                INSERT INTO user_details 
                (user_id, date_of_birth, sex, qualification, aadhaar_number)
                VALUES (%s, %s, %s, %s, %s)
                """, (user_id, date_of_birth, sex, qualification, aadhaar_number))

                connection.commit()
                flash('Admin created successfully!', 'success')
                return redirect(url_for('create_admin'))

            except Exception as e:
                if connection.in_transaction:
                    connection.rollback()
                flash(f'Error creating admin: {str(e)}', 'error')
                return redirect(url_for('create_admin'))

        
        # Improved query to ensure all admins appear
        cursor.execute("""
            SELECT 
                u.user_id, 
                u.username, 
                u.institution_id, 
                COALESCE(i.institution_name, 'No Institution') AS institution_name,
                ud.date_of_birth, 
                ud.sex, 
                ud.qualification, 
                ud.aadhaar_number,
                u.created_at
            FROM users u 
            LEFT JOIN user_details ud ON u.user_id = ud.user_id 
            LEFT JOIN institutions i ON u.institution_id = i.institution_id
            WHERE u.role_id = 'ROLE002' AND u.is_active = TRUE
            ORDER BY u.user_id ASC  
        """)
        admins = cursor.fetchall()
        
        # Get institutions for dropdown
        cursor.execute("SELECT institution_id, institution_name FROM institutions WHERE is_active = TRUE ORDER BY institution_name")
        institutions = cursor.fetchall()
        
        return render_template('create_admin.html', 
                            admins=admins, 
                            institutions=institutions, 
                            username=session['username'], 
                            role=session['role'])

    except Exception as e:
        flash(f'System error: {str(e)}', 'error')
        return redirect(url_for('super_admin_dashboard'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

# Updated update_admin route
@app.route('/super_admin/update_admin', methods=['POST'])
def update_admin():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('create_admin'))

    try:
        cursor = connection.cursor(dictionary=True)
        user_id = request.form['user_id']
        
        # Get updated data (only required fields)
        username = request.form['username'].strip()
        password = request.form.get('password')
        date_of_birth = request.form['date_of_birth']
        sex = request.form['sex']
        qualification = request.form['qualification']
        aadhaar_number = request.form['aadhaar_number']
        institution_id = request.form['institution_id']

        # Start transaction
        if not connection.in_transaction:
            connection.start_transaction()

        # Update username if changed
        cursor.execute("SELECT username FROM users WHERE user_id = %s", (user_id,))
        current_username = cursor.fetchone()['username']
        
        if username != current_username:
            cursor.execute("SELECT 1 FROM users WHERE username = %s AND user_id != %s", (username, user_id))
            if cursor.fetchone():
                flash('Username already taken', 'error')
                if connection.in_transaction:
                    connection.rollback()
                return redirect(url_for('create_admin'))
            
            cursor.execute("UPDATE users SET username = %s WHERE user_id = %s", (username, user_id))

        # Update password if provided
        if password:
            cursor.execute("UPDATE users SET password = %s WHERE user_id = %s", (password, user_id))

        # Update institution
        cursor.execute("UPDATE users SET institution_id = %s WHERE user_id = %s", (institution_id, user_id))

        # Update user details (only required fields)
        cursor.execute("""
        UPDATE user_details 
        SET date_of_birth = %s, sex = %s, qualification = %s, aadhaar_number = %s
        WHERE user_id = %s
        """, (date_of_birth, sex, qualification, aadhaar_number, user_id))

        connection.commit()
        flash('Admin updated successfully!', 'success')
        return redirect(url_for('create_admin'))

    except Exception as e:
        if connection.in_transaction:
            connection.rollback()
        flash(f'Error updating admin: {str(e)}', 'error')
        return redirect(url_for('create_admin'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()   

# Updated delete_admin route
@app.route('/super_admin/delete_admin', methods=['POST'])
def delete_admin():
    if 'user_id' not in session or session['role'] != 'super_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('create_admin'))

    try:
        cursor = connection.cursor(dictionary=True)
        user_id = request.form['user_id']

        # Prevent self-deletion
        if user_id == session['user_id']:
            flash('You cannot delete your own account', 'error')
            return redirect(url_for('create_admin'))

        # Start transaction
        if not connection.in_transaction:
            connection.start_transaction()
        
        # First delete from user_details
        cursor.execute("DELETE FROM user_details WHERE user_id = %s", (user_id,))
        
        # Then delete from users
        cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        
        connection.commit()
        flash('Admin deleted successfully', 'success')
        return redirect(url_for('create_admin'))

    except Exception as e:
        if connection.in_transaction:
            connection.rollback()
        flash(f'Error deleting admin: {str(e)}', 'error')
        return redirect(url_for('create_admin'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/super_admin/loinc_management')
def loinc_management():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    try:
        cursor.execute("""
            SELECT loinc_code, loinc_longcommonname, loinc_dispname, 
                   loinc_system, loinc_status, 
                   loinc_uom, loinc_unitsource
            FROM loinc_master
            ORDER BY loinc_code ASC
        """)
        loincs = cursor.fetchall()
    
    except Exception as e:
        print(f"Database error: {str(e)}")
        loincs = []
    
    finally:
        cursor.close()
        conn.close()
    
    return render_template('loinc_management.html', loincs=loincs)

@app.route('/save_loinc', methods=['POST'])
def save_loinc():
    data = request.get_json()
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if this is an update or insert
        is_update = 'loinc_code' in data and data['loinc_code']
        
        if is_update:  # Update existing record
            cursor.execute("""
                UPDATE loinc_master SET
                    loinc_longcommonname = %s,
                    loinc_dispname = %s,
                    loinc_system = %s,
                    loinc_status = %s,
                    loinc_uom = %s,
                    loinc_unitsource = %s
                WHERE loinc_code = %s
            """, (
                data['loinc_longcommonname'],
                data['loinc_dispname'],
                data['loinc_system'],
                data['loinc_status'],
                data['loinc_uom'],
                data['loinc_unitsource'],
                data['loinc_code']
            ))
            message = 'LOINC updated successfully'
        else:  # Insert new record
            cursor.execute("""
                INSERT INTO loinc_master (
                    loinc_code, loinc_longcommonname, loinc_dispname,
                    loinc_system, loinc_status,
                    loinc_uom, loinc_unitsource
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                data['loinc_code'],
                data['loinc_longcommonname'],
                data['loinc_dispname'],
                data['loinc_system'],
                data['loinc_status'],
                data['loinc_uom'],
                data['loinc_unitsource']
            ))
            message = 'LOINC created successfully'
        
        conn.commit()
        return jsonify({
            'success': True, 
            'message': message,
            'loinc_code': data['loinc_code']
        })
    
    except mysql.connector.Error as err:
        conn.rollback()
        if err.errno == 1062:
            return jsonify({
                'success': False, 
                'error': 'Duplicate LOINC code: ' + data['loinc_code']
            })
        return jsonify({'success': False, 'error': str(err)})
    
    finally:
        cursor.close()
        conn.close()

@app.route('/delete_loinc/<string:loinc_code>', methods=['DELETE'])
def delete_loinc(loinc_code):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("DELETE FROM loinc_master WHERE loinc_code = %s", (loinc_code,))
        conn.commit()
        return jsonify({
            'success': True, 
            'message': f'LOINC {loinc_code} deleted successfully'
        })
    
    except mysql.connector.Error as err:
        conn.rollback()
        if err.errno == 1451:
            return jsonify({
                'success': False,
                'error': f'Cannot delete LOINC {loinc_code} - it is referenced in other tables'
            })
        return jsonify({'success': False, 'error': str(err)})
    
    finally:
        cursor.close()
        conn.close()

@app.route('/bulk_save_loincs', methods=['POST'])
def bulk_save_loincs():
    data = request.get_json()
    conn = get_db_connection()
    cursor = conn.cursor()
    results = []
    
    try:
        for row in data['rows']:
            try:
                # Check if update or insert
                is_update = 'loinc_code' in row and row['loinc_code']
                
                if is_update:
                    cursor.execute("""
                        UPDATE loinc_master SET
                            loinc_longcommonname = %s,
                            loinc_dispname = %s,
                            loinc_system = %s,
                            loinc_status = %s,
                            loinc_uom = %s,
                            loinc_unitsource = %s
                        WHERE loinc_code = %s
                    """, (
                        row['loinc_longcommonname'],
                        row['loinc_dispname'],
                        row['loinc_system'],
                        row['loinc_status'],
                        row['loinc_uom'],
                        row['loinc_unitsource'],
                        row['loinc_code']
                    ))
                    result = {
                        'temp_id': row.get('temp_id'),
                        'loinc_code': row['loinc_code'],
                        'success': True,
                        'operation': 'update'
                    }
                else:
                    cursor.execute("""
                        INSERT INTO loinc_master (
                            loinc_code, loinc_longcommonname, loinc_dispname,
                            loinc_system, loinc_status,
                            loinc_uom, loinc_unitsource
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, (
                        row['loinc_code'],
                        row['loinc_longcommonname'],
                        row['loinc_dispname'],
                        row['loinc_system'],
                        row['loinc_status'],
                        row['loinc_uom'],
                        row['loinc_unitsource']
                    ))
                    result = {
                        'temp_id': row.get('temp_id'),
                        'loinc_code': row['loinc_code'],
                        'success': True,
                        'operation': 'insert'
                    }
                
                results.append(result)
            
            except mysql.connector.Error as err:
                results.append({
                    'temp_id': row.get('temp_id'),
                    'loinc_code': row.get('loinc_code'),
                    'success': False,
                    'error': str(err),
                    'operation': 'update' if is_update else 'insert'
                })
        
        conn.commit()
        return jsonify({
            'success': True,
            'message': 'Bulk save completed',
            'results': results
        })
    
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'error': str(e)})
    
    finally:
        cursor.close()
        conn.close()

@app.route('/_admin_dashboard')
def admin_dashboard():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    
    return render_template('admin_dashboard.html', 
                         username=session['username'], 
                         role=session['role'])          


@app.route('/admin/user_management', methods=['GET', 'POST'])
def user_management():
    if 'user_id' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        if request.method == 'POST':
            action = request.form.get('action')
            user_id = request.form.get('user_id')
            
            if action == 'add':
                # Collect form data
                user_data = {
                    'user_id': request.form.get('user_id'),
                    'user_name': request.form.get('user_name'),
                    'user_password': request.form.get('user_password'),
                    'user_type': request.form.get('user_type'),
                    'dob': request.form.get('dob'),
                    'sex': request.form.get('sex'),
                    'qualification': request.form.get('qualification'),
                    'aadhaar_number': request.form.get('aadhaar_number'),
                    'abha_id': request.form.get('abha_id', None),
                    'phone_number': request.form.get('phone_number'),
                    'email': request.form.get('email'),
                    'address': request.form.get('address')
                }
                
                # Calculate age from dob using datetime
                dob_date = datetime.strptime(user_data['dob'], '%Y-%m-%d').date()
                today = datetime.now().date()
                age = today.year - dob_date.year - ((today.month, today.day) < (dob_date.month, dob_date.day))
                user_data['age'] = age
                
                # Validate required fields
                required_fields = ['user_id', 'user_name', 'user_password', 'user_type',
                                  'dob', 'sex', 'qualification', 'aadhaar_number',
                                  'phone_number', 'email', 'address']
                
                missing_fields = [field for field in required_fields if not user_data.get(field)]
                
                if missing_fields:
                    flash(f'Missing required fields: {", ".join(missing_fields)}', 'error')
                    return redirect(url_for('user_management'))
                
                # Validate formats
                if not user_data['aadhaar_number'].isdigit() or len(user_data['aadhaar_number']) != 12:
                    flash('Aadhaar number must be 12 digits', 'error')
                    return redirect(url_for('user_management'))
                
                if not user_data['phone_number'].isdigit() or len(user_data['phone_number']) != 10:
                    flash('Contact number must be 10 digits', 'error')
                    return redirect(url_for('user_management'))
                
                # Check if user exists
                cursor.execute("SELECT user_id FROM user_records WHERE user_id = %s", (user_data['user_id'],))
                if cursor.fetchone():
                    flash('User ID already exists', 'error')
                    return redirect(url_for('user_management'))
                
                cursor.execute("SELECT email FROM user_records WHERE email = %s", (user_data['email'],))
                if cursor.fetchone():
                    flash('Email already exists', 'error')
                    return redirect(url_for('user_management'))
                
                # Insert into user_records table
                cursor.execute("""
                INSERT INTO user_records (
                    user_id, user_name, user_password, user_type, 
                    dob, age, sex, qualification, aadhaar_number, abha_id, 
                    phone_number, email, address, active_status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    user_data['user_id'],
                    user_data['user_name'],
                    user_data['user_password'],
                    user_data['user_type'],
                    user_data['dob'],
                    user_data['age'],
                    user_data['sex'],
                    user_data['qualification'],
                    user_data['aadhaar_number'],
                    user_data['abha_id'],
                    user_data['phone_number'],
                    user_data['email'],
                    user_data['address'],
                    1  # Active status
                ))
                
                connection.commit()
                flash('User created successfully!', 'success')
                return redirect(url_for('user_management'))
            
            elif action == 'edit':
                # Only update phone number and address
                phone_number = request.form.get('phone_number')
                address = request.form.get('address')
                
                # Validate contact number
                if not phone_number.isdigit() or len(phone_number) != 10:
                    flash('Contact number must be 10 digits', 'error')
                    return redirect(url_for('user_management'))
                
                # Update only contact details in database
                cursor.execute("""
                UPDATE user_records 
                SET 
                    phone_number = %s,
                    address = %s
                WHERE user_id = %s
                """, (
                    phone_number,
                    address,
                    user_id
                ))
                
                connection.commit()
                flash('User contact details updated successfully!', 'success')
                return redirect(url_for('user_management'))
            
            elif action in ['activate', 'deactivate']:
                active_status = 1 if action == 'activate' else 0
                cursor.execute("""
                UPDATE user_records 
                SET active_status = %s 
                WHERE user_id = %s
                """, (active_status, user_id))
                connection.commit()
                flash(f'User {action}d successfully!', 'success')
                return redirect(url_for('user_management'))
        
        # Fetch all users
        cursor.execute("""
        SELECT 
            user_id, 
            user_name, 
            user_type,
            phone_number,
            email,
            active_status
        FROM user_records
        ORDER BY active_status DESC, user_name
        """)
        users = cursor.fetchall()
        
        # Define roles for dropdown (removed as per requirement)
        roles = []
        
    except mysql.connector.Error as err:
        if connection.in_transaction:
            connection.rollback()
        flash(f'Database error: {err}', 'error')
    except Exception as e:
        flash(f'An error occurred: {str(e)}', 'error')
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
    
    return render_template('admin_user.html', 
                         users=users, 
                         roles=roles, 
                         username=session['username'], 
                         role=session['role'],
                         institution=session['institution'])

@app.route('/admin/get_user_details')
def get_user_details():
    if 'user_id' not in session or session['role'] != 'admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({'error': 'User ID required'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500
    
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
        SELECT 
            user_id,
            user_name,
            user_type,
            dob,
            sex,
            qualification,
            aadhaar_number,
            abha_id,
            phone_number,
            email,
            address
        FROM user_records
        WHERE user_id = %s
        """, (user_id,))
        
        user = cursor.fetchone()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Format date for HTML input
        if user['dob']:
            user['dob'] = user['dob'].strftime('%Y-%m-%d')
        
        return jsonify(user)
    except mysql.connector.Error as err:
        return jsonify({'error': f'Database error: {err}'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

def generate_next_permission_id():
    try:
        connection = get_db_connection()
        if not connection:
            return "PERM001"  
        
        cursor = connection.cursor()
        cursor.execute("SELECT MAX(permission_id) FROM role_permissions")
        result = cursor.fetchone()
        max_id = result[0] if result and result[0] else 'PERM000'
        
        # Extract numeric part and increment
        num_part = re.search(r'(\d+)', max_id)
        num = int(num_part.group(1)) if num_part else 0
        return f"PERM{num+1:03d}"
    
    except Exception as e:
        print(f"Error generating permission ID: {str(e)}")
        return "PERM001"
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/admin/assign_rights', methods=['GET', 'POST'])
def admin_assign_rights():
    # Check if user is logged in as admin
    if 'user_id' not in session:
        flash('Please log in first', 'error')
        return redirect(url_for('login'))
    
    if session.get('role') != 'admin':  # Use the role name from session
        flash('You do not have permission to access this page', 'error')
        return redirect(url_for('admin_dashboard'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection failed', 'error')
        return redirect(url_for('admin_dashboard'))
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        if request.method == 'POST':
            role_id = request.form.get('role_id')
            if not role_id:
                flash('Role ID is missing', 'error')
                return redirect(url_for('admin_assign_rights'))
            
            # Get checkbox values
            can_create = 1 if request.form.get('can_create') else 0
            can_view = 1 if request.form.get('can_view') else 0
            can_edit = 1 if request.form.get('can_edit') else 0
            can_delete = 1 if request.form.get('can_delete') else 0
            
            # Generate new permission ID
            permission_id = generate_next_permission_id()
            
            # Insert new permission record
            query = """
            INSERT INTO role_permissions 
            (permission_id, role_id, can_create, can_view, can_edit, can_delete)
            VALUES (%s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (
                permission_id, 
                role_id, 
                can_create, 
                can_view, 
                can_edit, 
                can_delete
            ))
            
            connection.commit()
            flash('Permissions saved successfully!', 'success')
            return redirect(url_for('admin_assign_rights'))
        
        # Get latest permissions for all roles including super admin
        cursor.execute("""
        SELECT 
            r.role_id, 
            r.role_name, 
            COALESCE(rp.can_create, 0) AS can_create,
            COALESCE(rp.can_view, 0) AS can_view,
            COALESCE(rp.can_edit, 0) AS can_edit,
            COALESCE(rp.can_delete, 0) AS can_delete
        FROM roles r
        LEFT JOIN (
            SELECT 
                role_id, 
                can_create,
                can_view,
                can_edit,
                can_delete,
                ROW_NUMBER() OVER (PARTITION BY role_id ORDER BY created_at DESC) AS rn
            FROM role_permissions
        ) rp ON r.role_id = rp.role_id AND rp.rn = 1
        ORDER BY r.role_name
        """)
        roles = cursor.fetchall()
        
        return render_template('admin_assign_rights.html', 
                             roles=roles, 
                             username=session['username'], 
                             role=session['role'],
                             institution=session['institution'])
    
    except Exception as e:
        if connection:
            connection.rollback()
        flash(f'Error: {str(e)}', 'error')
        return redirect(url_for('admin_assign_rights'))
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()


@app.route('/lab_admin_dashboard')
def lab_admin_dashboard():
    if 'user_id' not in session or session['role'] != 'lab_admin':
        return redirect(url_for('login'))
    
    return render_template('lab_admin_dashboard.html', 
                         username=session['username'], 
                         role=session['role'])        

# Calculate age from date of birth
def calculate_age(dob):
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

@app.route('/lab_admin/user_management', methods=['GET', 'POST'])
def lab_admin_user_management():
    if 'user_id' not in session or session.get('role') != 'lab_admin':
        return redirect(url_for('login'))

    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return render_template('lab_admin_user_management.html',
                               users=[],
                               roles=[],
                               username=session['username'],
                               role=session['role'])

    try:
        cursor = connection.cursor(dictionary=True)

        if request.method == 'POST':
            action = request.form.get('action')
            user_id = request.form.get('user_id')

            if action == 'add':
                form_data = {
                    'user_id': request.form.get('user_id'),
                    'user_name': request.form.get('username'),
                    'user_password': request.form.get('password'),
                    'user_type': request.form.get('user_type'),
                    'qualification': request.form.get('qualification'),
                    'aadhaar_number': request.form.get('aadhaar_number'),
                    'dob': request.form.get('date_of_birth'),
                    'sex': request.form.get('sex').lower(),
                    'phone_number': request.form.get('contact_number'),
                    'email': request.form.get('email'),
                    'address': request.form.get('address'),
                    'abha_id': request.form.get('abha_id', ''),
                }

                required_fields = [
                    'user_id', 'user_name', 'user_password', 'user_type',
                    'qualification', 'aadhaar_number', 'dob',
                    'sex', 'phone_number', 'email', 'address'
                ]
                missing = [f for f in required_fields if not form_data.get(f)]
                if missing:
                    flash(f'Missing fields: {", ".join(missing)}', 'error')
                    return redirect(url_for('lab_admin_user_management'))

                if not form_data['aadhaar_number'].isdigit() or len(form_data['aadhaar_number']) != 12:
                    flash('Aadhaar must be 12 digits', 'error')
                    return redirect(url_for('lab_admin_user_management'))

                if not form_data['phone_number'].isdigit() or len(form_data['phone_number']) != 10:
                    flash('Phone number must be 10 digits', 'error')
                    return redirect(url_for('lab_admin_user_management'))

                if not re.match(r"[^@]+@[^@]+\.[^@]+", form_data['email']):
                    flash('Invalid email format', 'error')
                    return redirect(url_for('lab_admin_user_management'))

                # Uniqueness checks
                cursor.execute("SELECT user_id FROM user_records WHERE user_id = %s", (form_data['user_id'],))
                if cursor.fetchone():
                    flash('User ID already exists', 'error')
                    return redirect(url_for('lab_admin_user_management'))

                cursor.execute("SELECT email FROM user_records WHERE email = %s", (form_data['email'],))
                if cursor.fetchone():
                    flash('Email already exists', 'error')
                    return redirect(url_for('lab_admin_user_management'))

                try:
                    dob = datetime.strptime(form_data['dob'], '%Y-%m-%d').date()
                    age = calculate_age(dob)

                    cursor.execute("""
                        INSERT INTO user_records (
                            user_id, user_name, user_password, user_type, 
                            dob, age, sex, qualification, 
                            aadhaar_number, abha_id, phone_number, 
                            email, address
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        form_data['user_id'],
                        form_data['user_name'],
                        form_data['user_password'],
                        form_data['user_type'],
                        form_data['dob'],
                        age,
                        form_data['sex'],
                        form_data['qualification'],
                        form_data['aadhaar_number'],
                        form_data['abha_id'],
                        form_data['phone_number'],
                        form_data['email'],
                        form_data['address']
                    ))
                    connection.commit()
                    flash('User created successfully!', 'success')
                except Exception as e:
                    connection.rollback()
                    flash(f'Insert error: {str(e)}', 'error')

                return redirect(url_for('lab_admin_user_management'))

            elif action in ['activate', 'deactivate']:
                try:
                    active_status = 1 if action == 'activate' else 0
                    cursor.execute("UPDATE user_records SET active_status = %s WHERE user_id = %s",
                                   (active_status, user_id))
                    connection.commit()
                    flash(f'User {action}d successfully!', 'success')
                except Exception as e:
                    connection.rollback()
                    flash(f'Update error: {str(e)}', 'error')

                return redirect(url_for('lab_admin_user_management'))
                
            elif action == 'edit':
                try:
                    # Get form data
                    form_data = {
                        'user_id': request.form.get('user_id'),
                        'user_name': request.form.get('username'),
                        'user_password': request.form.get('password'),
                        'user_type': request.form.get('user_type'),
                        'qualification': request.form.get('qualification'),
                        'aadhaar_number': request.form.get('aadhaar_number'),
                        'dob': request.form.get('date_of_birth'),
                        'sex': request.form.get('sex').lower(),
                        'phone_number': request.form.get('contact_number'),
                        'email': request.form.get('email'),
                        'address': request.form.get('address'),
                        'abha_id': request.form.get('abha_id', ''),
                    }
                    
                    # Calculate age
                    dob_date = datetime.strptime(form_data['dob'], '%Y-%m-%d').date()
                    age = calculate_age(dob_date)
                    
                    # Update query
                    cursor.execute("""
                        UPDATE user_records 
                        SET 
                            user_name = %s,
                            user_password = %s,
                            user_type = %s,
                            dob = %s,
                            age = %s,
                            sex = %s,
                            qualification = %s,
                            aadhaar_number = %s,
                            abha_id = %s,
                            phone_number = %s,
                            email = %s,
                            address = %s
                        WHERE user_id = %s
                    """, (
                        form_data['user_name'],
                        form_data['user_password'],
                        form_data['user_type'],
                        form_data['dob'],
                        age,
                        form_data['sex'],
                        form_data['qualification'],
                        form_data['aadhaar_number'],
                        form_data['abha_id'],
                        form_data['phone_number'],
                        form_data['email'],
                        form_data['address'],
                        form_data['user_id']
                    ))
                    connection.commit()
                    flash('User updated successfully!', 'success')
                except Exception as e:
                    connection.rollback()
                    flash(f'Update error: {str(e)}', 'error')
                
                return redirect(url_for('lab_admin_user_management'))

        # GET request: Show all users
        cursor.execute("""
        SELECT 
            user_id, 
            user_name AS username, 
            user_type AS role_name, 
            active_status AS is_active, 
            phone_number AS contact_number, 
            email, 
            aadhaar_number, 
            dob AS date_of_birth, 
            age,
            sex, 
            address, 
            qualification,
            abha_id
        FROM user_records
        ORDER BY active_status DESC, user_name
        """)
        users = cursor.fetchall()
        roles = list(set(user['role_name'] for user in users))

        return render_template('lab_admin_user_management.html',
                               users=users,
                               roles=roles,
                               username=session.get('username', ''),
                               role=session.get('role', ''))

    except Exception as e:
        if connection:
            connection.rollback()
        flash(f'Unhandled error: {str(e)}', 'error')
        return render_template('lab_admin_user_management.html',
                               users=[],
                               roles=[],
                               username=session.get('username', ''),
                               role=session.get('role', ''))
    finally:
        if connection:
            cursor.close()
            connection.close()

# Lab Admin - Assign Rights
@app.route('/lab_admin/assign_rights', methods=['GET', 'POST'])
def lab_admin_assign_rights():
    if 'user_id' not in session or session['role'] != 'lab_admin':
        return redirect(url_for('login'))

    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return redirect(url_for('lab_admin_dashboard'))

    try:
        cursor = connection.cursor(dictionary=True)

        if request.method == 'POST':
            role_id = request.form['role_id']
            can_create = 1 if 'can_create' in request.form else 0
            can_view = 1 if 'can_view' in request.form else 0
            can_edit = 1 if 'can_edit' in request.form else 0
            can_delete = 1 if 'can_delete' in request.form else 0

            # Check if permissions already exist for this role
            cursor.execute("SELECT permission_id FROM role_permissions WHERE role_id = %s", (role_id,))
            existing_permission = cursor.fetchone()

            if existing_permission:
                # Update existing permissions
                cursor.execute("""
                    UPDATE role_permissions 
                    SET can_create = %s,
                        can_view = %s,
                        can_edit = %s,
                        can_delete = %s
                    WHERE role_id = %s
                """, (can_create, can_view, can_edit, can_delete, role_id))
            else:
                # Insert new permissions
                permission_id = str(uuid.uuid4())
                cursor.execute("""
                    INSERT INTO role_permissions 
                    (permission_id, role_id, can_create, can_view, can_edit, can_delete)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (permission_id, role_id, can_create, can_view, can_edit, can_delete))

            connection.commit()
            flash('Permissions updated successfully', 'success')
            return redirect(url_for('lab_admin_assign_rights'))

        # Get roles limited to lab staff
        cursor.execute("""
            SELECT r.role_id, r.role_name, 
                   COALESCE(rp.can_create, 0) as can_create,
                   COALESCE(rp.can_view, 0) as can_view,
                   COALESCE(rp.can_edit, 0) as can_edit,
                   COALESCE(rp.can_delete, 0) as can_delete
            FROM roles r
            LEFT JOIN role_permissions rp ON r.role_id = rp.role_id
            WHERE r.role_name IN ('technician', 'lab_assistant')
            ORDER BY r.role_name
        """)
        roles = cursor.fetchall()

        return render_template('lab_admin_assign_rights.html',
                               roles=roles,
                               username=session['username'],
                               role=session['role'])
    
    except Exception as e:
        if connection.in_transaction:
            connection.rollback()
        flash(f'Error updating permissions: {str(e)}', 'error')
        return redirect(url_for('lab_admin_assign_rights'))
    
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@app.route('/lab_admin/manage_lab_services', methods=['GET'])
def lab_admin_manage_lab_services():
    if 'user_id' not in session or session['role'] != 'lab_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        
        search_query = request.args.get('search', '')
        
        # Updated query to match new table schema
        query = """
        SELECT service_code, service_name, loinc_code, service_uom, 
               active_status
        FROM services
        WHERE 1=1
        """
        params = []
        
        if search_query:
            query += " AND (service_name LIKE %s OR loinc_code LIKE %s OR service_code LIKE %s)"
            params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])
        
        cursor.execute(query, params)
        services = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        return render_template('lab_admin_manage_lab_services.html', 
                             services=services, 
                             search_query=search_query,
                             username=session['username'], 
                             role=session['role'],
                             institution=session['institution'])
    
    return redirect(url_for('lab_admin_dashboard'))

@app.route('/lab_admin/toggle_service_assignment', methods=['POST'])
def toggle_service_assignment():
    if 'user_id' not in session or session['role'] != 'lab_admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    service_code = request.form['service_code']  
    action = request.form['action']
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor()
        
        # Update active_status based on action
        if action == 'add':
            query = "UPDATE services SET active_status = 1 WHERE service_code = %s"
        elif action == 'remove':
            query = "UPDATE services SET active_status = 0 WHERE service_code = %s"
        
        cursor.execute(query, (service_code,))
        connection.commit()
        cursor.close()
        connection.close()
        
        return jsonify({'success': True})
    
    return jsonify({'error': 'Database connection failed'}), 500

@app.route('/get_loinc_unit')
def get_loinc_unit():
    loinc_code = request.args.get('loinc_code')
    if not loinc_code:
        return jsonify({'error': 'Missing LOINC code'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        # Get the most common unit for this LOINC code
        query = """
        SELECT unit 
        FROM normal_range 
        WHERE loinc_code = %s 
        GROUP BY unit
        ORDER BY COUNT(*) DESC
        LIMIT 1
        """
        cursor.execute(query, (loinc_code,))
        result = cursor.fetchone()
        
        if result:
            return jsonify({'unit': result['unit']})
        else:
            return jsonify({'unit': ''})
            
    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/get_normal_range')
def get_normal_range():
    loinc_code = request.args.get('loinc_code')
    age_from = request.args.get('age_from')
    age_to = request.args.get('age_to')
    sex = request.args.get('sex')
    age = request.args.get('age')  # New parameter for single age
    
    # If age parameter is provided, use it for both from and to
    if age:
        age_from = age
        age_to = age
    
    # Validate inputs
    if not all([loinc_code, age_from, age_to, sex]):
        return jsonify({'error': 'Missing parameters'}), 400
    
    try:
        age_from = int(age_from)
        age_to = int(age_to)
    except ValueError:
        return jsonify({'error': 'Invalid age format'}), 400
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Find the most relevant normal range
        query = """
        SELECT low_limit, high_limit 
        FROM normal_range 
        WHERE loinc_code = %s 
          AND (sex = %s OR sex = 'both')
          AND age_from <= %s 
          AND age_to >= %s 
        ORDER BY 
          CASE 
            WHEN sex = %s THEN 0 
            ELSE 1 
          END,
          (age_to - age_from) ASC
        LIMIT 1
        """
        cursor.execute(query, (loinc_code, sex, age_from, age_to, sex))
        result = cursor.fetchone()
        
        if result:
            return jsonify({
                'low_limit': result['low_limit'],
                'high_limit': result['high_limit']
            })
        else:
            return jsonify({'message': 'No matching range found'})
            
    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/lab_admin/loinc_normal_ranges', methods=['GET', 'POST'])
def lab_admin_loinc_normal_ranges():
    if 'user_id' not in session:
        flash('You are not logged in. Please log in to access this page.', 'error')
        return redirect(url_for('login'))
    
    if session.get('role', '').lower() != 'lab_admin':
        flash('You do not have permission to access this page.', 'error')
        return redirect(url_for('lab_admin_dashboard'))
    
    connection = get_db_connection()
    if not connection:
        flash('Database connection error', 'error')
        return render_template('lab_admin_loinc_normal_ranges.html',
                                selected_loinc='',
                                ranges=[],
                                existing_data_message='',
                                username=session.get('username', ''),
                                role=session.get('role', ''),
                                institution=session.get('institution', ''),
                                loinc_codes=[],
                                unit='')
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Get all distinct LOINC codes
        cursor.execute("SELECT DISTINCT loinc_code FROM normal_range ORDER BY loinc_code")
        loinc_codes = [row['loinc_code'] for row in cursor.fetchall()]
        
        selected_loinc = request.args.get('loinc_code', '')
        unit = ''
        
        # Get unit for selected LOINC if exists
        if selected_loinc:
            cursor.execute("""
                SELECT unit 
                FROM normal_range 
                WHERE loinc_code = %s 
                GROUP BY unit
                ORDER BY COUNT(*) DESC
                LIMIT 1
            """, (selected_loinc,))
            unit_result = cursor.fetchone()
            if unit_result:
                unit = unit_result['unit']
        
        # POST: Add new range
        if request.method == 'POST':
            loinc_code = request.form['loinc_code']
            age_from = request.form['age_from']
            age_to = request.form['age_to']
            sex = request.form['sex']
            unit = request.form['unit']
            low_limit = request.form['low_limit']
            high_limit = request.form['high_limit']

            # Validate age
            if not age_from or not age_to:
                flash('Please enter both age values', 'error')
                return redirect(url_for('lab_admin_loinc_normal_ranges', loinc_code=loinc_code))
                
            if int(age_from) > int(age_to):
                flash('Age "From" must be less than or equal to "To"', 'error')
                return redirect(url_for('lab_admin_loinc_normal_ranges', loinc_code=loinc_code))

            # Validate limits
            is_abnormal = False
            try:
                low = float(low_limit)
                high = float(high_limit)
                if low > high:
                    flash('Low limit cannot be greater than high limit', 'error')
                    return redirect(url_for('lab_admin_loinc_normal_ranges', loinc_code=loinc_code))
                if (low < 0) or (high > 10000):  # Example government threshold
                    is_abnormal = True
            except ValueError:
                flash('Invalid number format for limits', 'error')
                return redirect(url_for('lab_admin_loinc_normal_ranges', loinc_code=loinc_code))

            # Overlap check
            overlap_query = """
                SELECT * FROM normal_range 
                WHERE loinc_code = %s
                  AND sex = %s
                  AND (
                    (age_from BETWEEN %s AND %s) 
                    OR (age_to BETWEEN %s AND %s)
                    OR (%s BETWEEN age_from AND age_to)
                    OR (%s BETWEEN age_from AND age_to)
                  )
            """
            cursor.execute(overlap_query, (
                loinc_code, sex,
                int(age_from), int(age_to),
                int(age_from), int(age_to),
                int(age_from), int(age_to)
            ))
            if cursor.fetchall():
                flash('A normal range already exists for this age group and sex', 'error')
                return redirect(url_for('lab_admin_loinc_normal_ranges', loinc_code=loinc_code))

            # Insert
            insert_query = """
                INSERT INTO normal_range 
                (loinc_code, sex, age_from, age_to, unit, low_limit, high_limit, is_abnormal)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(insert_query, (
                loinc_code, sex, int(age_from), int(age_to),
                unit, low_limit, high_limit, is_abnormal
            ))
            range_id = cursor.lastrowid
            connection.commit()

            # Alert if abnormal
            if is_abnormal:
                alert_query = """
                    INSERT INTO government_alerts 
                    (loinc_code, alert_message, alert_date) 
                    VALUES (%s, %s, NOW())
                """
                cursor.execute(alert_query, (
                    loinc_code,
                    f"Abnormal range defined (ID:{range_id}): {low_limit}-{high_limit} {unit} for age {age_from}-{age_to}"
                ))
                connection.commit()
                flash('Normal range added with GOVERNMENT ALERT', 'warning')
            else:
                flash('Normal range added successfully', 'success')

            return redirect(url_for('lab_admin_loinc_normal_ranges', loinc_code=loinc_code))

        # Existing ranges
        ranges = []
        existing_data_message = ""
        if selected_loinc:
            cursor.execute("""
                SELECT range_id, loinc_code, sex, age_from, age_to, 
                       unit, low_limit, high_limit, is_abnormal
                FROM normal_range 
                WHERE loinc_code = %s
                ORDER BY age_from, age_to, sex
            """, (selected_loinc,))
            ranges = cursor.fetchall()
            if ranges:
                existing_data_message = f"Existing ranges for {selected_loinc}:\n"
                for r in ranges:
                    status = " (ABNORMAL)" if r['is_abnormal'] else ""
                    existing_data_message += (
                        f"- Age: {r['age_from']}-{r['age_to']}, "
                        f"Sex: {r['sex']}, "
                        f"Range: {r['low_limit']}-{r['high_limit']} {r['unit']}{status}\n"
                    )

        return render_template('lab_admin_loinc_normal_ranges.html',
                                selected_loinc=selected_loinc,
                                ranges=ranges,
                                existing_data_message=existing_data_message,
                                username=session['username'],
                                role=session['role'],
                                institution=session['institution'],
                                loinc_codes=loinc_codes,
                                unit=unit)

    except Error as e:
        flash(f'Database error: {e}', 'error')
        return render_template('lab_admin_loinc_normal_ranges.html',
                                selected_loinc='',
                                ranges=[],
                                existing_data_message='',
                                username=session['username'],
                                role=session['role'],
                                institution=session['institution'],
                                loinc_codes=loinc_codes,
                                unit='')
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/delete_normal_range/<int:range_id>', methods=['DELETE'])
def delete_normal_range(range_id):
    if 'user_id' not in session or session.get('role', '').lower() != 'lab_admin':
        return jsonify({'error': 'Unauthorized'}), 401
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Database connection error'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        # Get LOINC code before deleting
        cursor.execute("SELECT loinc_code FROM normal_range WHERE range_id = %s", (range_id,))
        result = cursor.fetchone()
        loinc_code = result['loinc_code'] if result else None

        # Delete the range
        cursor.execute("DELETE FROM normal_range WHERE range_id = %s", (range_id,))

        # Delete associated alert
        if loinc_code:
            cursor.execute("""
                DELETE FROM government_alerts 
                WHERE loinc_code = %s 
                AND alert_message LIKE %s
            """, (loinc_code, f"%ID:{range_id}%"))

        connection.commit()
        return jsonify({'success': True, 'loinc_code': loinc_code})

    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@app.route('/lab_admin/order_test_details', methods=['GET', 'POST'])
def lab_admin_order_test_details():
    if 'user_id' not in session or session['role'] != 'lab_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        
        patient_id = request.args.get('patient_id', '')
        facility_id = request.args.get('facility_id', '')
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        
        # Get all facilities
        cursor.execute("SELECT institution_id, institution_name FROM institutions")
        facilities = cursor.fetchall()
        
        # Get orders based on filters
        query = """
        SELECT o.order_id, o.patient_id, p.first_name, p.last_name, p.sex, p.age, 
               o.facility_id, i.institution_name as facility_name, 
               o.order_date, o.status,
               COUNT(od.order_detail_id) as num_tests,
               SUM(CASE WHEN od.status = 'completed' THEN 1 ELSE 0 END) as completed_tests
        FROM test_orders o
        JOIN patients p ON o.patient_id = p.patient_id
        JOIN institutions i ON o.facility_id = i.institution_id
        LEFT JOIN order_details od ON o.order_id = od.order_id
        WHERE o.facility_id = %s
        """
        params = [session.get('institution_id')]
        
        if patient_id:
            query += " AND o.patient_id LIKE %s"
            params.append(f"%{patient_id}%")
        
        if date_from and date_to:
            query += " AND o.order_date BETWEEN %s AND %s"
            params.extend([date_from, date_to])
        
        query += " GROUP BY o.order_id ORDER BY o.order_date DESC"
        
        cursor.execute(query, params)
        orders = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        return render_template('lab_admin_order_test_details.html', 
                             orders=orders,
                             facilities=facilities,
                             selected_patient=patient_id,
                             selected_facility=facility_id,
                             date_from=date_from,
                             date_to=date_to,
                             username=session['username'], 
                             role=session['role'],
                             institution=session['institution'])
    
    return redirect(url_for('lab_admin_dashboard'))

@app.route('/lab_admin/order_details/<int:order_id>', methods=['GET', 'POST'])
def lab_admin_order_details(order_id):
    if 'user_id' not in session or session['role'] != 'lab_admin':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    if connection:
        cursor = connection.cursor(dictionary=True)
        
        if request.method == 'POST':
            # Update test results
            for key, value in request.form.items():
                if key.startswith('result_'):
                    order_detail_id = key.split('_')[1]
                    
                    query = """
                    UPDATE order_details 
                    SET result_value = %s, result_unit = %s, result_notes = %s,
                        status = 'completed', completed_at = NOW(), completed_by = %s
                    WHERE order_detail_id = %s
                    """
                    cursor.execute(query, (
                        request.form.get(f'result_{order_detail_id}'),
                        request.form.get(f'unit_{order_detail_id}'),
                        request.form.get(f'notes_{order_detail_id}'),
                        session['user_id'],
                        order_detail_id
                    ))
            
            connection.commit()
        
        # Get order header
        cursor.execute("""
        SELECT o.*, p.first_name, p.last_name, p.sex, p.age,
               i.institution_name as facility_name, 
               u.username as doctor_name
        FROM test_orders o
        JOIN patients p ON o.patient_id = p.patient_id
        JOIN institutions i ON o.facility_id = i.institution_id
        JOIN users u ON o.doctor_id = u.user_id
        WHERE o.order_id = %s
        """, (order_id,))
        order_header = cursor.fetchone()
        
        # Get order details
        cursor.execute("""
        SELECT od.*, ls.service_name, ls.loinc_code, ls.unit as default_unit,
               lnr.normal_range_min, lnr.normal_range_max, lnr.unit as range_unit
        FROM order_details od
        JOIN lab_services ls ON od.service_id = ls.service_id
        LEFT JOIN loinc_normal_ranges lnr ON ls.loinc_code = lnr.loinc_code
            AND (lnr.age_min IS NULL OR %s >= lnr.age_min)
            AND (lnr.age_max IS NULL OR %s <= lnr.age_max)
            AND (lnr.sex = 'any' OR lnr.sex = %s)
        WHERE od.order_id = %s
        """, (order_header['age'], order_header['age'], order_header['sex'], order_id))
        order_details = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        return render_template('lab_admin_order_details.html', 
                             order_header=order_header,
                             order_details=order_details,
                             username=session['username'], 
                             role=session['role'],
                             institution=session['institution'])
    
    return redirect(url_for('lab_admin_dashboard'))

# Doctor Routes

@app.route('/doctor/dashboard')
def doctor_dashboard():
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        print("Unauthorized access to doctor dashboard")  # Debug
        return redirect(url_for('login'))
    
    try:
        connection = get_db_connection()
        if not connection:
            flash('Database connection error', 'error')
            return redirect(url_for('login'))
        
        with connection.cursor(dictionary=True) as cursor:
            # Get recent patients
            cursor.execute("""
                SELECT p.patient_id, p.first_name, p.last_name, p.sex, p.age,
                       MAX(o.created_at) as last_visit_date,
                       COUNT(o.order_id) as total_visits
                FROM test_orders o
                JOIN patients p ON o.patient_id = p.patient_id
                WHERE o.doctor_id = %s
                GROUP BY p.patient_id, p.first_name, p.last_name, p.sex, p.age
                ORDER BY last_visit_date DESC
                LIMIT 10
            """, (session['user_id'],))
            patients = cursor.fetchall()
            
            # Get today's appointment count
            cursor.execute("""
                SELECT COUNT(DISTINCT patient_id) as todays_appointments
                FROM test_orders
                WHERE doctor_id = %s AND DATE(created_at) = CURDATE()
            """, (session['user_id'],))
            stats = cursor.fetchone()
            
            return render_template('doctor_dashboard.html', 
                                patients=patients,
                                stats=stats,
                                username=session['username'], 
                                role=session['role'],
                                institution=session['institution'],
                                active_page='dashboard')
    
    except Exception as e:
        print(f"Dashboard error: {str(e)}")
        flash('Error loading dashboard', 'error')
        return redirect(url_for('login'))
    finally:
        if 'connection' in locals() and connection.is_connected():
            connection.close()

def generate_next_patient_id():
    connection = get_db_connection()
    cursor = connection.cursor()
    
    try:
        # Get the maximum patient_id
        cursor.execute("SELECT MAX(patient_id) as max_id FROM patients")
        result = cursor.fetchone()
        max_id = result[0] if result[0] else 'PAT000'
        
        # Extract the numeric part and increment
        num_part = int(max_id[3:])
        next_num = num_part + 1
        next_id = f"PAT{next_num:03d}"
        
        return next_id
    except Exception as e:
        print(f"Error generating patient ID: {e}")
        # Fallback to simple increment if error
        return "PAT001"
    finally:
        cursor.close()
        connection.close()

@app.route('/doctor/get_next_patient_id')
def get_next_patient_id():
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        return jsonify({'error': 'Unauthorized'}), 401
    
    patient_id = generate_next_patient_id()
    return jsonify({'patient_id': patient_id})

@app.route('/doctor/create_patient', methods=['GET', 'POST'])
def doctor_create_patient():
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        connection = None
        try:
            # Validate required fields
            required_fields = ['title', 'first_name', 'last_name', 
                             'date_of_birth', 'sex', 'contact_number',
                             'address_line1', 'city', 'state', 'pin_code']
            
            for field in required_fields:
                if not request.form.get(field):
                    flash(f'{field.replace("_", " ").title()} is required', 'error')
                    return redirect(url_for('doctor_create_patient'))
            
            # Validate date of birth
            try:
                dob = datetime.strptime(request.form['date_of_birth'], '%Y-%m-%d')
                if dob > datetime.today():
                    flash('Date of birth cannot be in the future', 'error')
                    return redirect(url_for('doctor_create_patient'))
            except ValueError:
                flash('Invalid date format', 'error')
                return redirect(url_for('doctor_create_patient'))
            
            # Validate contact number
            if not re.match(r'^[0-9]{10}$', request.form['contact_number']):
                flash('Contact number must be 10 digits', 'error')
                return redirect(url_for('doctor_create_patient'))
            
            # Generate patient ID
            patient_id = generate_next_patient_id()
            
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            
            # Check for duplicate ABHA ID if provided
            abha_id = request.form.get('abha_id', '')
            if abha_id:
                cursor.execute("SELECT 1 FROM patients WHERE abha_id = %s", (abha_id,))
                if cursor.fetchone():
                    flash('ABHA ID already exists', 'error')
                    return redirect(url_for('doctor_create_patient'))
            
            # Calculate age
            today = datetime.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            
            # Insert patient
            query = """
            INSERT INTO patients 
            (patient_id, title, first_name, last_name, 
             date_of_birth, age, sex, marital_status, occupation, 
             guardian_name, contact_number, address_line1, address_line2, 
             city, state, pin_code, email, aadhaar_number, abha_id, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (
                patient_id, 
                request.form['title'], 
                request.form['first_name'], 
                request.form['last_name'], 
                request.form['date_of_birth'], 
                age, 
                request.form['sex'], 
                request.form.get('marital_status', ''), 
                request.form.get('occupation', ''), 
                request.form.get('guardian_name', ''), 
                request.form['contact_number'], 
                request.form['address_line1'], 
                request.form.get('address_line2', ''), 
                request.form['city'], 
                request.form['state'], 
                request.form['pin_code'], 
                request.form.get('email', ''), 
                request.form.get('aadhaar_number', ''), 
                abha_id, 
                session['user_id']
            ))
            connection.commit()
            
            flash(f'Patient {patient_id} created successfully', 'success')
            return redirect(url_for('doctor_patient_details', patient_id=patient_id))
        
        except mysql.connector.Error as err:
            if connection:
                connection.rollback()
            error_msg = {
                1062: "Patient ID or ABHA ID already exists",
                1048: "Required field missing"
            }.get(err.errno, f'Database error: {err}')
            flash(error_msg, 'error')
        except Exception as e:
            if connection:
                connection.rollback()
            flash(f'Error creating patient: {str(e)}', 'error')
        finally:
            if connection and connection.is_connected():
                connection.close()
    
    # GET request - show form
    return render_template('doctor_patient_details.html',  # Changed filename here
                         username=session['username'],
                         role=session['role'],
                         institution=session['institution'])

@app.route('/doctor/patient_details/<patient_id>')
def doctor_patient_details(patient_id):
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        return redirect(url_for('login'))
    
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT * FROM patients WHERE patient_id = %s", (patient_id,))
        patient = cursor.fetchone()
        
        if not patient:
            flash('Patient not found', 'error')
            return redirect(url_for('doctor_dashboard'))
        
        return render_template('doctor_patient_details.html',
                             patient=patient,
                             username=session['username'],
                             role=session['role'],
                             institution=session['institution'])
    finally:
        cursor.close()
        connection.close()

@app.route('/doctor/complaints', methods=['GET'])
def doctor_complaints():
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        return redirect(url_for('login'))
    
    return render_template('doctor_complaints.html',
                         username=session['username'], 
                         role=session['role'],
                         institution=session['institution'],
                         active_page='complaints')

@app.route('/doctor/get_patient_by_id', methods=['GET'])
def get_patient_by_id():
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        return jsonify({'error': 'Unauthorized'}), 401
    
    patient_id = request.args.get('patient_id')
    visit_date = request.args.get('visit_date')
    
    if not patient_id or not visit_date:
        return jsonify({'error': 'Patient ID and visit date are required'}), 400
    
    try:
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database connection failed'}), 500
            
        with conn.cursor(dictionary=True) as cursor:
            # Get patient details
            cursor.execute(
                "SELECT patient_id, first_name, last_name, age, sex FROM patients WHERE patient_id = %s",
                (patient_id,)
            )
            patient = cursor.fetchone()
            
            if not patient:
                return jsonify({'error': 'Patient not found'}), 404
            
            # Get patient's complaint history for specific date
            cursor.execute(
                "SELECT complaint_text, recommendation, created_at FROM complaints "
                "WHERE patient_id = %s AND DATE(created_at) = %s "
                "ORDER BY created_at DESC",
                (patient_id, visit_date)
            )
            complaints = cursor.fetchall()
            
            return jsonify({
                'patient_id': patient['patient_id'],
                'name': f"{patient['first_name']} {patient['last_name']}",
                'age': patient['age'],
                'sex': patient['sex'],
                'complaints': complaints
            })
            
    except Exception as e:
        print(f"Error fetching patient: {str(e)}")
        return jsonify({'error': 'Server error'}), 500
    finally:
        if 'conn' in locals() and conn.is_connected():
            conn.close()

@app.route('/doctor/save_complaint', methods=['POST'])
def save_complaint():
    if 'user_id' not in session or session.get('role').lower() != 'doctor':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    
    patient_id = request.form.get('patient_id')
    complaint_text = request.form.get('complaint_text')
    recommendation = request.form.get('recommendation', '')
    visit_date = request.form.get('visit_date')
    doctor_id = session['user_id']
    
    if not patient_id or not visit_date:
        return jsonify({'success': False, 'message': 'Patient ID and visit date are required'}), 400
    
    if not complaint_text or len(complaint_text) < 20:
        return jsonify({'success': False, 'message': 'Complaint must be at least 20 characters'}), 400
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'success': False, 'message': 'Database connection error'}), 500
    
    try:
        with conn.cursor() as cursor:
            # Get doctor's institution ID
            cursor.execute(
                "SELECT institution_id FROM users WHERE user_id = %s",
                (doctor_id,)
            )
            doctor = cursor.fetchone()
            
            if not doctor or not doctor[0]:
                return jsonify({'success': False, 'message': 'Doctor institution not found'}), 400
                
            institution_id = doctor[0]
            
            # Verify patient exists
            cursor.execute(
                "SELECT patient_id FROM patients WHERE patient_id = %s",
                (patient_id,)
            )
            patient = cursor.fetchone()
            
            if not patient:
                return jsonify({'success': False, 'message': 'Patient not found'}), 404
            
            # Generate complaint ID
            complaint_id = f"COMP-{uuid.uuid4().hex[:10].upper()}"
            
            # Convert visit_date to datetime
            visit_datetime = datetime.strptime(visit_date, '%Y-%m-%d')
            
            # Insert complaint with specified visit date
            cursor.execute(
                "INSERT INTO complaints (complaint_id, patient_id, institution_id, doctor_id, complaint_text, recommendation, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (complaint_id, patient_id, institution_id, doctor_id, complaint_text, recommendation, visit_datetime)
            )
            conn.commit()
            
            return jsonify({
                'success': True,
                'message': 'Complaint recorded successfully',
                'complaint_id': complaint_id
            })
            
    except Exception as e:
        print(f"Error saving complaint: {str(e)}")
        conn.rollback()
        return jsonify({'success': False, 'message': 'Error saving complaint'}), 500
    finally:
        if conn and conn.is_connected():
            conn.close()

@app.route('/doctor/order_test', methods=['GET'])
def order_test():
    if 'user_id' not in session or session.get('role') != 'doctor':
        return redirect(url_for('login'))
    
    patient_id = request.args.get('patient_id')
    
    try:
        conn = get_db_connection()
        if not conn:
            flash('Database connection error', 'error')
            return redirect(url_for('doctor_dashboard'))
            
        with conn.cursor(dictionary=True) as cursor:
            patient_name = ''
            age = ''
            sex = ''
            
            # Get patient details if patient_id is provided
            if patient_id:
                cursor.execute(
                    "SELECT first_name, last_name, age, sex FROM patients WHERE patient_id = %s",
                    (patient_id,)
                )
                patient = cursor.fetchone()
                
                if patient:
                    patient_name = f"{patient['first_name']} {patient['last_name']}"
                    age = patient['age']
                    sex = patient['sex']
                else:
                    flash('Patient not found', 'error')
            
            # Get available labs from labs table
            cursor.execute("""
                SELECT lab_id, lab_name 
                FROM labs 
                WHERE is_active = TRUE
            """)
            labs = cursor.fetchall()
            
            # Get doctor's institution ID
            cursor.execute(
                "SELECT institution_id FROM users WHERE user_id = %s",
                (session['user_id'],)
            )
            user_data = cursor.fetchone()
            institution_id = user_data['institution_id'] if user_data else None
            
            return render_template('order_test.html',
                                patient_id=patient_id or '',
                                patient_name=patient_name,
                                age=age,
                                sex=sex,
                                labs=labs,
                                username=session['username'], 
                                role=session['role'],
                                institution=session.get('institution', ''),
                                institution_id=institution_id,
                                active_page='orders')
    
    except Exception as e:
        print(f"Order test error: {str(e)}")
        flash('Error loading order test page', 'error')
        return redirect(url_for('doctor_dashboard'))
    finally:
        if conn and conn.is_connected():
            conn.close()

@app.route('/doctor/get_available_tests')
def get_available_tests():
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor(dictionary=True) as cursor:
            cursor.execute("""
                SELECT service_name, service_code, loinc_code 
                FROM services
                WHERE active_status = 1
            """)
            tests = cursor.fetchall()
            return jsonify({'success': True, 'tests': tests})
    except Exception as e:
        print(f"Error fetching tests: {str(e)}")
        return jsonify({'success': False, 'message': 'Error fetching tests'}), 500
    finally:
        if conn and conn.is_connected():
            conn.close()

@app.route('/doctor/create_test_order', methods=['POST'])
def create_test_order():
    if 'user_id' not in session or session.get('role') != 'doctor':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
        
    data = request.get_json()
    patient_id = data.get('patient_id')
    lab_id = data.get('lab_id')
    tests = data.get('tests', [])
    institution_id = data.get('institution_id')

    # Validation checks
    if not patient_id:
        return jsonify({'success': False, 'message': 'Patient ID is required'}), 400
    
    if not lab_id:
        return jsonify({'success': False, 'message': 'Lab selection is required'}), 400
    
    if not tests:
        return jsonify({'success': False, 'message': 'At least one test is required'}), 400

    if not institution_id:
        return jsonify({'success': False, 'message': 'Institution ID is missing'}), 400
    
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Generate unique IDs
        order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"
        
        # Insert test order
        cursor.execute(
            """
            INSERT INTO test_orders (
                order_id, patient_id, doctor_id, institution_id, lab_id, status
            ) VALUES (%s, %s, %s, %s, %s, 'pending')
            """,
            (
                order_id, 
                patient_id, 
                session['user_id'], 
                institution_id,
                lab_id
            )
        )
        
        # Create order items
        order_items = []
        for test in tests:
            if not test.get('code') or not test.get('loinc'):
                continue  # Skip invalid tests
                
            order_item_id = f"ITEM-{uuid.uuid4().hex[:8].upper()}"
            instruction = test.get('instruction', 'No special instructions')
            
            cursor.execute(
                """
                INSERT INTO order_items (
                    order_item_id, order_id, service_code, loinc_code, 
                    instructions, status
                ) VALUES (%s, %s, %s, %s, %s, 'pending')
                """,
                (
                    order_item_id,
                    order_id,
                    test['code'],
                    test['loinc'],
                    instruction
                )
            )
            order_items.append({
                'order_item_id': order_item_id,
                'service_code': test['code'],
                'loinc_code': test['loinc'],
                'instructions': instruction
            })
        
        conn.commit()
        
        # Log successful order creation
        print(f"""
        [ORDER CREATED SUCCESSFULLY]
        Order ID: {order_id}
        Patient ID: {patient_id}
        Doctor ID: {session['user_id']}
        Institution ID: {institution_id}
        Lab ID: {lab_id}
        Tests: {len(tests)} items
        """)
        
        return jsonify({
            'success': True, 
            'message': 'Order submitted successfully',
            'order_id': order_id,
            'test_count': len(tests)
        })
        
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Database error: {str(e)}"
        print(f"[ORDER FAILED] {error_msg}")
        return jsonify({'success': False, 'message': error_msg}), 500
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()

@app.route('/doctor/get_order_slip_data/<order_id>')
def get_order_slip_data(order_id):
    if 'user_id' not in session or session.get('role') != 'doctor':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401
    
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor(dictionary=True) as cursor:
            # Get order and patient details (removed order_date)
            cursor.execute("""
                SELECT o.order_id, p.patient_id, 
                    CONCAT(p.first_name, ' ', p.last_name) AS patient_name,
                    p.age, p.sex
                FROM test_orders o
                JOIN patients p ON o.patient_id = p.patient_id
                WHERE o.order_id = %s AND o.doctor_id = %s
            """, (order_id, session['user_id']))
            order = cursor.fetchone()
            
            if not order:
                return jsonify({'success': False, 'message': 'Order not found'}), 404
            
            # Get order items
            cursor.execute("""
                SELECT i.service_code, i.loinc_code, i.instructions
                FROM order_items i
                WHERE i.order_id = %s
            """, (order_id,))
            tests = cursor.fetchall()
            
            return jsonify({
                'success': True,
                'order_id': order['order_id'],
                'patient_id': order['patient_id'],
                'patient_name': order['patient_name'],
                'age': order['age'],
                'sex': order['sex'],
                'tests': tests
            })
    
    except Exception as e:
        print(f"Error fetching order slip data: {str(e)}")
        return jsonify({'success': False, 'message': 'Error fetching order details'}), 500
    finally:
        if conn and conn.is_connected():
            conn.close()

@app.route('/lab_technician/dashboard')
def technician_dashboard():
    if 'user_id' not in session or session['role'] != 'technician':
        return redirect(url_for('login'))
    return render_template('technician_dashboard.html', 
                          username=session['username'],
                          role=session['role'])

@app.route('/lab_technician/orders_page', methods=['GET', 'POST'])
def lab_technician_orders():
    # Auth
    if 'user_id' not in session or session.get('role') != 'technician':
        return redirect(url_for('technician_dashboard'))

    conn = get_db_connection()
    if not conn:
        flash('Database connection error', 'error')
        return redirect(url_for('technician_dashboard'))

    try:
        cur = conn.cursor(dictionary=True)

        # Technician's facility (institution) from users table
        cur.execute("SELECT institution_id FROM users WHERE user_id = %s", (session['user_id'],))
        user_info = cur.fetchone()
        facility_id = user_info['institution_id'] if user_info else None

        # If technician has no facility, show nothing (or remove this to show all)
        if not facility_id:
            orders = []
            filters = {'from_date': '', 'to_date': '', 'patient_id': '', 'status': ''}
            return render_template('order_management.html',
                                   orders=orders,
                                   filters=filters,
                                   username=session.get('username'),
                                   role=session.get('role'))

        # Filters
        filters = {
            'from_date': request.form.get('fromDate', ''),
            'to_date': request.form.get('toDate', ''),
            'patient_id': request.form.get('patientId', '').strip(),
            'status': request.form.get('status', '').strip()
        }

        # Build query
        query = """
            SELECT
                lo.transaction_id,
                lo.patient_id,
                lo.patient_name,
                lo.sex,
                lo.age,
                lo.abha_id,
                lo.no_of_tests,
                lo.ordered_on,
                lo.status
            FROM lab_orders lo
            WHERE lo.facility_id = %s
        """
        params = [facility_id]

        if filters['from_date']:
            query += " AND DATE(lo.ordered_on) >= %s"
            params.append(filters['from_date'])
        if filters['to_date']:
            query += " AND DATE(lo.ordered_on) <= %s"
            params.append(filters['to_date'])
        if filters['patient_id']:
            query += " AND lo.patient_id = %s"
            params.append(filters['patient_id'])
        if filters['status']:
            query += " AND lo.status = %s"
            params.append(filters['status'])

        query += " ORDER BY lo.ordered_on DESC"

        cur.execute(query, params)
        rows = cur.fetchall()

        # Normalize for template
        orders = []
        for r in rows:
            ordered_on_str = r['ordered_on'].strftime('%Y-%m-%d %H:%M:%S') if isinstance(r['ordered_on'], datetime) else (r['ordered_on'] or '')
            orders.append({
                'transaction_id': r['transaction_id'],
                'patient_id': r['patient_id'],
                'patient_name': r['patient_name'],
                'sex': r['sex'],
                'age': r['age'],
                'abha_id': r['abha_id'],
                'no_of_tests': r.get('no_of_tests', 0),
                'ordered_on': ordered_on_str,
                'status': r['status']
            })

        return render_template('order_management.html',
                               orders=orders,
                               filters=filters,
                               username=session.get('username'),
                               role=session.get('role'))

    except Exception as e:
        app.logger.exception("Error fetching orders")
        flash(f'Error loading orders: {str(e)}', 'error')
        return redirect(url_for('technician_dashboard'))
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass

# ---------- ORDER DETAILS ----------
@app.route('/order_details/<transaction_id>')
def order_details(transaction_id):
    if 'user_id' not in session or session.get('role') != 'technician':
        return redirect(url_for('technician_dashboard'))

    conn = get_db_connection()
    if not conn:
        flash('Database connection error', 'error')
        return redirect(url_for('lab_technician_orders'))

    try:
        cur = conn.cursor(dictionary=True)

        # Pull order by transaction_id
        cur.execute("""
            SELECT lo.*, i.institution_name AS facility_name, u.username AS doctor_name
            FROM lab_orders lo
            LEFT JOIN institutions i ON lo.facility_id = i.institution_id
            LEFT JOIN users u ON lo.doctor_id = u.user_id
            WHERE lo.transaction_id = %s
        """, (transaction_id,))
        order = cur.fetchone()
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('lab_technician_orders'))

        if isinstance(order.get('ordered_on'), datetime):
            order['ordered_on'] = order['ordered_on'].strftime('%Y-%m-%d %H:%M:%S')

        # Tests for that order (optional table)
        cur.execute("""
            SELECT id, test_id, test_name, status, result_value, result_unit, notes
            FROM order_tests
            WHERE transaction_id = %s
            ORDER BY id ASC
        """, (transaction_id,))
        tests = cur.fetchall()

        # Render a minimal details page inline (or make a template 'order_details.html')
        html = ["<h2>Order Details</h2>"]
        html.append(f"<p><b>Transaction:</b> {order['transaction_id']}</p>")
        html.append(f"<p><b>Patient:</b> {order['patient_id']} - {order['patient_name']} ({order['sex']}, {order['age']})</p>")
        html.append(f"<p><b>ABHA:</b> {order['abha_id']}</p>")
        html.append(f"<p><b>Status:</b> {order['status']}</p>")
        html.append(f"<p><b>Facility:</b> {order.get('facility_name') or order.get('facility_id')}</p>")
        html.append(f"<p><b>Doctor:</b> {order.get('doctor_name') or order.get('doctor_id')}</p>")
        html.append(f"<p><b>Ordered On:</b> {order['ordered_on']}</p>")
        html.append("<hr><h3>Tests</h3>")
        if tests:
            html.append("<ul>")
            for t in tests:
                html.append(f"<li>{t['test_id']} - {t['test_name']} | {t['status']} | {t.get('result_value') or ''} {t.get('result_unit') or ''}</li>")
            html.append("</ul>")
        else:
            html.append("<p>No tests recorded for this order.</p>")
        html.append("<p><a href='/lab_technician/orders_page'>Back to Orders</a></p>")
        return "".join(html)

    except Exception as e:
        app.logger.exception("Error fetching order details")
        flash('Error loading order details', 'error')
        return redirect(url_for('lab_technician_orders'))
    finally:
        try:
            cur.close()
            conn.close()
        except:
            pass

if __name__ == '__main__':
    app.run(debug=True)