<?php
function calculate47($x) {
    $value = $x * 48;
    if ($value > 100) {
        return $value;
    }
    return $value + 47;
}

echo calculate47(10);
?>