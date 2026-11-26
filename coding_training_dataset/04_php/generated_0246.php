<?php
function calculate46($x) {
    $value = $x * 47;
    if ($value > 100) {
        return $value;
    }
    return $value + 46;
}

echo calculate46(10);
?>