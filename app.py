from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import pymysql
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
import qrcode
from io import BytesIO
import os
from datetime import datetime
import json

app = Flask(__name__)
CORS(app)

# Database configuration
db_config = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', ''),
    'database': os.getenv('MYSQL_DATABASE', 'invoice_generator'),
    'port': int(os.getenv('MYSQL_PORT', 3306)),
    'cursorclass': pymysql.cursors.DictCursor
}

def get_db_connection():
    try:
        connection = pymysql.connect(**db_config)
        return connection
    except pymysql.Error as e:
        print(f"Database connection error: {e}")
        return None

def init_database():
    """Initialize database with required tables"""
    # First connect without database to create it if needed
    try:
        connection = pymysql.connect(
            host=db_config['host'],
            user=db_config['user'],
            password=db_config['password'],
            port=db_config['port']
        )
        
        with connection.cursor() as cursor:
            # Create database if it doesn't exist
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_config['database']}")
            connection.commit()
        
        connection.close()
        
        # Now connect to the database
        connection = pymysql.connect(**db_config)
        
        with connection.cursor() as cursor:
            # Create invoices table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS invoices (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    invoice_number VARCHAR(50) UNIQUE NOT NULL,
                    business_name VARCHAR(255),
                    business_address TEXT,
                    business_email VARCHAR(255),
                    business_phone VARCHAR(50),
                    client_name VARCHAR(255),
                    client_address TEXT,
                    client_email VARCHAR(255),
                    invoice_date DATE,
                    due_date DATE,
                    items JSON,
                    notes TEXT,
                    total DECIMAL(10, 2),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.commit()
            print("Database initialized successfully")
            return True
    except pymysql.Error as e:
        print(f"Error initializing database: {e}")
        return False
    finally:
        if 'connection' in locals():
            connection.close()

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy', 'message': 'API is running'})

@app.route('/api/invoices', methods=['POST'])
def create_invoice():
    """Create and save a new invoice"""
    try:
        data = request.json
        print(f"Received invoice data: {data}")
        
        # Support both camelCase and snake_case field names
        invoice_number = data.get('invoice_number') or data.get('invoiceNumber')
        business_name = data.get('business_name') or data.get('businessName')
        business_address = data.get('business_address') or data.get('businessAddress')
        business_email = data.get('business_email') or data.get('businessEmail')
        business_phone = data.get('business_phone') or data.get('businessPhone')
        client_name = data.get('client_name') or data.get('clientName')
        client_address = data.get('client_address') or data.get('clientAddress')
        client_email = data.get('client_email') or data.get('clientEmail')
        invoice_date = data.get('invoice_date') or data.get('invoiceDate')
        due_date = data.get('due_date') or data.get('dueDate')
        
        # Validate required fields
        if not invoice_number:
            print("Error: Invoice number is required")
            return jsonify({'error': 'Invoice number is required'}), 400
        
        connection = get_db_connection()
        if not connection:
            print("Error: Database connection failed")
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with connection.cursor() as cursor:
                # Convert items to JSON string
                items_json = json.dumps(data.get('items', []))
                
                # Parse dates
                parsed_invoice_date = None
                parsed_due_date = None
                if invoice_date:
                    parsed_invoice_date = datetime.strptime(invoice_date, '%Y-%m-%d').date()
                if due_date:
                    parsed_due_date = datetime.strptime(due_date, '%Y-%m-%d').date()
                
                sql = """
                    INSERT INTO invoices 
                    (invoice_number, business_name, business_address, business_email, business_phone,
                     client_name, client_address, client_email, invoice_date, due_date, items, notes, total)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                
                print(f"Executing SQL with invoice_number: {invoice_number}")
                cursor.execute(sql, (
                    invoice_number,
                    business_name,
                    business_address,
                    business_email,
                    business_phone,
                    client_name,
                    client_address,
                    client_email,
                    parsed_invoice_date,
                    parsed_due_date,
                    items_json,
                    data.get('notes'),
                    data.get('total', 0)
                ))
                
                connection.commit()
                invoice_id = cursor.lastrowid
                print(f"Invoice saved successfully with ID: {invoice_id}")
                
                return jsonify({
                    'message': 'Invoice created successfully',
                    'invoice_id': invoice_id,
                    'invoice_number': invoice_number
                }), 201
                
        except pymysql.IntegrityError as e:
            print(f"IntegrityError: {e}")
            return jsonify({'error': 'Invoice number already exists'}), 409
        except pymysql.Error as e:
            print(f"Database error: {e}")
            connection.rollback()
            return jsonify({'error': f'Database error: {str(e)}'}), 500
        finally:
            connection.close()
            
    except Exception as e:
        print(f"Server error: {e}")
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/api/invoices', methods=['GET'])
def get_invoices():
    """Get all invoices"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM invoices ORDER BY created_at DESC")
                invoices = cursor.fetchall()
                
                # Parse JSON items for each invoice
                for invoice in invoices:
                    if invoice.get('items'):
                        invoice['items'] = json.loads(invoice['items'])
                
                return jsonify(invoices), 200
                
        except pymysql.Error as e:
            return jsonify({'error': f'Database error: {str(e)}'}), 500
        finally:
            connection.close()
            
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/api/invoices/<int:invoice_id>', methods=['GET'])
def get_invoice(invoice_id):
    """Get a specific invoice by ID"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT * FROM invoices WHERE id = %s", (invoice_id,))
                invoice = cursor.fetchone()
                
                if not invoice:
                    return jsonify({'error': 'Invoice not found'}), 404
                
                # Parse JSON items
                if invoice.get('items'):
                    invoice['items'] = json.loads(invoice['items'])
                
                return jsonify(invoice), 200
                
        except pymysql.Error as e:
            return jsonify({'error': f'Database error: {str(e)}'}), 500
        finally:
            connection.close()
            
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/api/invoices/pdf', methods=['POST'])
def generate_pdf():
    """Generate PDF for an invoice"""
    try:
        data = request.json
        
        # Create PDF in memory
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
        elements = []
        styles = getSampleStyleSheet()
        
        # Title
        title = Paragraph("INVOICE", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 12))
        
        # Invoice Info
        invoice_info = f"""
        <b>Invoice Number:</b> {data.get('invoice_number', 'N/A')}<br/>
        <b>Date:</b> {data.get('invoice_date', 'N/A')}<br/>
        <b>Due Date:</b> {data.get('due_date', 'N/A')}
        """
        elements.append(Paragraph(invoice_info, styles['Normal']))
        elements.append(Spacer(1, 12))
        
        # Business Info
        business_info = f"""
        <b>From:</b><br/>
        {data.get('business_name', 'N/A')}<br/>
        {data.get('business_address', '')}<br/>
        {data.get('business_email', '')}<br/>
        {data.get('business_phone', '')}
        """
        elements.append(Paragraph(business_info, styles['Normal']))
        elements.append(Spacer(1, 12))
        
        # Client Info
        client_info = f"""
        <b>Bill To:</b><br/>
        {data.get('client_name', 'N/A')}<br/>
        {data.get('client_address', '')}<br/>
        {data.get('client_email', '')}
        """
        elements.append(Paragraph(client_info, styles['Normal']))
        elements.append(Spacer(1, 24))
        
        # Items Table
        items = data.get('items', [])
        if items:
            table_data = [['Description', 'Quantity', 'Price', 'Total']]
            for item in items:
                table_data.append([
                    item.get('description', ''),
                    str(item.get('quantity', 0)),
                    f"${item.get('price', 0):.2f}",
                    f"${item.get('quantity', 0) * item.get('price', 0):.2f}"
                ])
            
            table = Table(table_data, colWidths=[3*inch, 1*inch, 1*inch, 1*inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            elements.append(table)
        
        elements.append(Spacer(1, 24))
        
        # Total
        total = data.get('total', 0)
        total_text = f"""
        <b>Subtotal:</b> ${total:.2f}<br/>
        <b>Tax (0%):</b> $0.00<br/>
        <b>Total:</b> ${total:.2f}
        """
        elements.append(Paragraph(total_text, styles['Normal']))
        
        # Notes
        if data.get('notes'):
            elements.append(Spacer(1, 24))
            elements.append(Paragraph(f"<b>Notes:</b><br/>{data['notes']}", styles['Normal']))
        
        # Build PDF
        doc.build(elements)
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"invoice-{data.get('invoice_number', 'draft')}.pdf",
            mimetype='application/pdf'
        )
        
    except Exception as e:
        return jsonify({'error': f'PDF generation error: {str(e)}'}), 500

@app.route('/api/invoices/qrcode', methods=['POST'])
def generate_qrcode():
    """Generate QR code for an invoice"""
    try:
        data = request.json
        
        # Create QR code data
        qr_data = {
            'invoice_number': data.get('invoice_number'),
            'business_name': data.get('business_name'),
            'client_name': data.get('client_name'),
            'total': data.get('total'),
            'invoice_date': data.get('invoice_date')
        }
        
        qr_string = json.dumps(qr_data)
        
        # Generate QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_string)
        qr.make(fit=True)
        
        # Create image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save to buffer
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"qrcode-{data.get('invoice_number', 'draft')}.png",
            mimetype='image/png'
        )
        
    except Exception as e:
        return jsonify({'error': f'QR code generation error: {str(e)}'}), 500

if __name__ == '__main__':
    # Initialize database on startup
    print("Initializing database...")
    init_database()
    
    # Run Flask app
    app.run(debug=True, host='0.0.0.0', port=5000)
