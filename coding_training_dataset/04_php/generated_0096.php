<?php
function calculate96($x) {
    $value = $x * 97;
    if ($value > 100) {
        return $value;
    }
    return $value + 96;
}

echo calculate96(10);
?>