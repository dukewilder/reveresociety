# Putting reveresociety.org Online

The website is this folder. GitHub Pages hosts it, and Web3Forms delivers the three forms (Add Your Name, The Midnight Ride signup and Contact) to your inbox.

## 1. Get the forms key

1. Go to web3forms.com.
2. Type the email address that should receive signups and messages, and click **Create Access Key**.
3. Web3Forms emails you a key, a long line of letters and numbers.
4. Keep the key handy for step 2.

## 2. Turn on GitHub Pages

The site is already in the **dukewilder/reveresociety** repository.

1. In the repository, open **Settings**, then **Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**, pick **main** and **/ (root)**, and click **Save**.
3. To add the forms key from step 1, open **js/config.js** in the repository on GitHub, click the pencil icon, paste the key between the two quote marks, and click **Commit changes**.

## 3. Connect the domain

The **CNAME** file already tells GitHub the site lives at reveresociety.org.

1. In **Settings**, then **Pages**, type reveresociety.org in **Custom domain** and save.
2. Where you bought the domain, add these DNS records:
   - Four **A** records for the bare domain (@): 185.199.108.153, 185.199.109.153, 185.199.110.153 and 185.199.111.153
   - One **CNAME** record for **www** pointing to dukewilder.github.io
3. Once GitHub shows the domain as working, tick **Enforce HTTPS**.

## 4. Test the forms

1. Visit the live site and add your own name.
2. You should land on the Welcome page and get an email from Web3Forms within a minute.
3. Do the same with the newsletter signup and the contact form.

## 5. The email address

The site lists contact@reveresociety.org. Create that address with your domain's email or forwarding service so messages reach you.

## Updating the site

Change the files and upload them to the repository again. GitHub publishes the new version within a minute or two.
