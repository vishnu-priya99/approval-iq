import os
import sys
import subprocess

# Ensure Pillow is installed
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Pillow is not installed. Installing it via pip...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image, ImageDraw, ImageFont

def create_receipt(filename: str, lines: list):
    width, height = 600, 750
    # Create white canvas
    img = Image.new("RGB", (width, height), color="white")
    draw = ImageDraw.Draw(img)
    
    # Outer border
    draw.rectangle([15, 15, width - 15, height - 15], outline="#1e293b", width=3)
    # Inner border line
    draw.rectangle([20, 20, width - 20, height - 20], outline="#cbd5e1", width=1)
    
    # Set up fonts
    try:
        # Arial is guaranteed on Windows
        title_font = ImageFont.truetype("arial.ttf", 24)
        subtitle_font = ImageFont.truetype("arial.ttf", 14)
        body_font = ImageFont.truetype("arial.ttf", 16)
        body_bold_font = ImageFont.truetype("arial.ttf", 17)
    except IOError:
        # Fallback to default
        title_font = ImageFont.load_default()
        subtitle_font = ImageFont.load_default()
        body_font = ImageFont.load_default()
        body_bold_font = ImageFont.load_default()
        
    y = 50
    
    for line in lines:
        if line == "---":
            # Draw dashed separator
            draw.line([40, y + 10, width - 40, y + 10], fill="#94a3b8", width=1)
            y += 25
        elif line.startswith("[CENTER]"):
            text = line.replace("[CENTER]", "").strip()
            # Calculate width to center
            try:
                text_w = draw.textlength(text, font=title_font)
            except AttributeError:
                # Old Pillow support
                text_w = len(text) * 12
            x = (width - text_w) // 2
            draw.text((x, y), text, fill="#0f172a", font=title_font)
            y += 35
        elif line.startswith("[SUB]"):
            text = line.replace("[SUB]", "").strip()
            try:
                text_w = draw.textlength(text, font=subtitle_font)
            except AttributeError:
                text_w = len(text) * 7
            x = (width - text_w) // 2
            draw.text((x, y), text, fill="#64748b", font=subtitle_font)
            y += 22
        elif line.startswith("[BOLD]"):
            text = line.replace("[BOLD]", "").strip()
            draw.text((50, y), text, fill="#0f172a", font=body_bold_font)
            y += 25
        elif "\t" in line:
            parts = line.split("\t")
            draw.text((50, y), parts[0], fill="#334155", font=body_font)
            if len(parts) > 1:
                # Right aligned item
                try:
                    val_w = draw.textlength(parts[1], font=body_font)
                except AttributeError:
                    val_w = len(parts[1]) * 9
                draw.text((width - 50 - val_w, y), parts[1], fill="#0f172a", font=body_bold_font)
            y += 25
        else:
            draw.text((50, y), line, fill="#334155", font=body_font)
            y += 25
            
    # Save the file
    os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
    img.save(filename)
    print(f"Successfully generated receipt: {filename}")

if __name__ == "__main__":
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_receipts")
    
    # 1. Auto Approve
    create_receipt(
        os.path.join(out_dir, "receipt_auto_approve.png"),
        [
            "[CENTER] ELITE STAY HOTELS",
            "[SUB] 55 Luxury Boulevard, Corporate District, Mumbai",
            "[SUB] Phone: +91 22 5555 1234  |  Email: contact@elitestay.com",
            "[SUB] GSTIN: 27AAAAA1111A1Z1",
            "---",
            "INVOICE DETAILS",
            "Invoice No:\tINV-2026-9988",
            "Invoice Date:\t2026-07-15",
            "Guest Name:\tSarah Jenkins",
            "Employee ID:\tEMP001",
            "Category:\tHotel",
            "---",
            "BILLING BREAKDOWN\tAMOUNT",
            "Standard Suite Room Rent (2 nights)\t5,000.00 INR",
            "---",
            "Subtotal\t5,000.00 INR",
            "CGST (9.0%)\t450.00 INR",
            "SGST (9.0%)\t450.00 INR",
            "IGST (0.0%)\t0.00 INR",
            "---",
            "[BOLD] TOTAL PAID (INR)\t5,900.00 INR",
            "---",
            "[CENTER] Thank you for staying with us!",
            "[SUB] Powered by ApprovalIQ Demo Assets"
        ]
    )
    
    # 2. Review Needed (Category mismatch or Limit exceed)
    create_receipt(
        os.path.join(out_dir, "receipt_review.png"),
        [
            "[CENTER] GOURMET CATERING SERVICES",
            "[SUB] 12 Foodie Lane, Culinary Gardens, Pune",
            "[SUB] Phone: +91 20 8888 5678  |  Email: catering@gourmet.com",
            "[SUB] GSTIN: 27FOODD2222F2Z2",
            "---",
            "BILL RECEIPT",
            "Bill No:\tBILL-330011",
            "Bill Date:\t2026-07-16",
            "Claimed By:\tDavid Miller",
            "Employee ID:\tEMP002",
            "Category:\tFood",
            "---",
            "PARTICULARS\tTOTAL",
            "Premium Corporate Buffet Lunch (50 Pax)\t6,000.00 INR",
            "---",
            "Subtotal\t6,000.00 INR",
            "CGST (0.0%)\t0.00 INR",
            "SGST (0.0%)\t0.00 INR",
            "---",
            "[BOLD] TOTAL CHARGED (INR)\t6,000.00 INR",
            "---",
            "[CENTER] Fresh & Delicious Meals Delivered Daily",
            "[SUB] Powered by ApprovalIQ Demo Assets"
        ]
    )
    
    # 3. Flagged
    create_receipt(
        os.path.join(out_dir, "receipt_flagged.png"),
        [
            "[CENTER] SHELL TECH SOLUTIONS",
            "[SUB] Tech Plaza, Sector V, Noida, Uttar Pradesh",
            "[SUB] Phone: +91 120 7777 9000  |  Email: retail@shelltech.com",
            "[SUB] GSTIN: 27SUSPEND1111S1",
            "---",
            "TAX INVOICE",
            "Invoice No:\tSTS-44331",
            "Invoice Date:\t2026-07-17",
            "Customer Name:\tAlex Rivera",
            "Employee ID:\tEMP003",
            "Category:\tOffice Supplies",
            "---",
            "PRODUCT DETAILS\tPRICE",
            "Premium Ergonomic Split Keyboard\t6,500.00 INR",
            "Wireless Vertical Precision Mouse\t2,000.00 INR",
            "---",
            "Subtotal\t8,500.00 INR",
            "CGST (0.0%)\t0.00 INR",
            "SGST (0.0%)\t0.00 INR",
            "---",
            "[BOLD] TOTAL AMOUNT DUE (INR)\t8,500.00 INR",
            "---",
            "[CENTER] Next-Gen Technology Solutions",
            "[SUB] GST Registration status subject to local audits."
        ]
    )
